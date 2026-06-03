from __future__ import annotations

import base64
import hashlib
import json
import ssl
import time
import traceback
from urllib.parse import quote_plus

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from flask import Flask, jsonify, request
from pymongo import MongoClient

import config as default_config
from auth import AuthenticationModule
from cert_handler import PeerCertWSGIRequestHandler


def create_app(config_module=default_config, auth_module=None, mongo_client=None) -> Flask:
    """Create the Flask app with injectable dependencies for tests."""
    app = Flask(__name__)
    app.config["AURA_CONFIG"] = config_module
    app.config["AUTH_MODULE"] = auth_module or AuthenticationModule(config_module)

    client = mongo_client or _create_mongo_client(config_module.persistence)
    db = client[config_module.persistence["database"]]
    collection = db[config_module.persistence["collection"]]
    collection_log = db[config_module.persistence["collection_log"]]
    decision_log = db[config_module.persistence["decision_log"]]

    @app.route("/pseudonyms")
    def pseudonym_list():
        """List pseudonyms known locally or by the configured Conym service."""
        return json.dumps(list(app.config["AUTH_MODULE"].get_pseudonyms()))

    @app.route("/config")
    def client_config():
        """Return sampling settings consumed by AURA clients."""
        return json.dumps(config_module.client)

    @app.route("/persist", methods=["POST"])
    def persist_data():
        """Store raw experiment data so privacy-preserving replays are possible."""
        try:
            pseudonym = _request_pseudonym(config_module)
            json_data = request.get_json()
            if not json_data:
                return jsonify({"error": "Invalid or missing JSON data"}), 400

            timestamp = json_data.get("timestamp")
            session_id = json_data.get("sessionId")
            data = json_data.get("data")
            if timestamp is None or session_id is None or data is None:
                return jsonify({"error": "Missing required fields: 'timestamp', 'sessionId', or 'data'"}), 400

            collection.insert_one(
                {
                    "pseudonym": pseudonym,
                    "legitimate": json_data.get("legitimate"),
                    "timestamp": timestamp,
                    "sessionId": session_id,
                    "data": data,
                    "durations": json_data.get("durations"),
                }
            )
            return jsonify({"success": True}), 200
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            print(traceback.format_exc())
            return jsonify({"error": f"Server error: {str(exc)}"}), 500

    @app.route("/status")
    def pseudonym_status():
        """Return the authentication status for the requesting certificate."""
        try:
            validation_error = validate_certificate(request.environ.get("peercert"))
            if validation_error:
                return jsonify(validation_error[0]), validation_error[1]
            pseudonym = compute_pseudonym(request.environ.get("peercert"))
            return app.config["AUTH_MODULE"].is_authenticated(pseudonym)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            print(traceback.format_exc())
            return jsonify({"error": f"Server error: {str(exc)}"}), 500

    @app.route("/authenticate", methods=["POST"])
    def authenticate():
        """Authenticate a device from submitted behavior embeddings."""
        try:
            pseudonym = _request_pseudonym(config_module, form_payload=True)
            embeddings = request.form.get("embeddings")
            if not embeddings:
                return jsonify({"error": "Missing embeddings"}), 400

            try:
                json_embs = json.loads(embeddings)
            except json.JSONDecodeError:
                return jsonify({"error": "Invalid JSON in embeddings"}), 400

            auth_result, calc_scores = app.config["AUTH_MODULE"].perform_authentication(pseudonym, json_embs)
            collection_log.insert_one(
                {"pseudonym": pseudonym, "result": auth_result, "timestamp": current_milli_time()}
            )

            try:
                decision_log.insert_one(
                    {"pseudonym": pseudonym, "result": calc_scores, "timestamp": current_milli_time()}
                )
            except Exception:
                print(traceback.format_exc())

            return jsonify({"pseudonym": pseudonym, "authResult": str(auth_result)}), 200
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            print(traceback.format_exc())
            return jsonify({"error": f"Server error: {str(exc)}"}), 500

    @app.route("/system")
    def system_status():
        """Return whether Redis and the optional Conym integration are reachable."""
        return str(app.config["AUTH_MODULE"].is_up())

    return app


def _create_mongo_client(persistence_config):
    host = persistence_config["host"]
    port = persistence_config["port"]
    user = persistence_config.get("user")
    password = persistence_config.get("password")
    if user and password:
        credentials = f"{quote_plus(user)}:{quote_plus(password)}@"
    else:
        credentials = ""
    return MongoClient(f"mongodb://{credentials}{host}:{port}/")


def _request_pseudonym(config_module, form_payload: bool = False) -> str:
    if config_module.certificate_based:
        certificate = request.environ.get("peercert")
        validation_error = validate_certificate(certificate)
        if validation_error:
            raise ValueError(validation_error[0]["error"])
        return compute_pseudonym(certificate)

    payload = request.form if form_payload else (request.get_json(silent=True) or {})
    return validate_device_info(payload.get("deviceId"), payload.get("deviceSecret"))


def validate_certificate(certificate):
    """Validate that a request includes a TLS-verified client certificate."""
    if not certificate:
        return {"error": "Certificate not provided"}, 400
    return None


def compute_pseudonym(certificate):
    """Hash a certificate public key into a URL-safe pseudonymous identifier."""
    try:
        public_key = certificate.get_pubkey().to_cryptography_key()
        if not isinstance(public_key, rsa.RSAPublicKey):
            raise ValueError("Unsupported public key type")
        public_key_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        digest = hashlib.sha256(public_key_bytes).digest()
        return base64.urlsafe_b64encode(digest).decode("utf-8")
    except Exception as exc:
        raise ValueError(f"Error computing pseudonym: {str(exc)}") from exc


def current_milli_time():
    return round(time.time() * 1000)


def compute_device_id(device_secret: str) -> str:
    try:
        digest = hashlib.sha256(device_secret.encode()).digest()
        return base64.urlsafe_b64encode(digest).decode("utf-8")
    except Exception as exc:
        raise ValueError(f"Error computing pseudonym: {str(exc)}") from exc


def validate_device_info(device_id: str, device_secret: str):
    if device_secret is None or device_secret.strip() == "":
        raise ValueError("Authentication error: Invalid device secret")
    if compute_device_id(device_secret) != device_id:
        raise ValueError("Authentication error: Device ID mismatch")
    return device_id


if __name__ == "__main__":
    app = create_app()
    ssl_context = ssl.create_default_context(
        purpose=ssl.Purpose.CLIENT_AUTH,
        cafile=default_config.tls["ca_cert"],
    )
    ssl_context.load_cert_chain(
        certfile=default_config.tls["server_cert"],
        keyfile=default_config.tls["server_key"],
    )
    ssl_context.verify_mode = ssl.CERT_REQUIRED

    app.run(
        host="0.0.0.0",
        port=5050,
        ssl_context=ssl_context,
        request_handler=PeerCertWSGIRequestHandler,
    )
