import requests
import json
import logging
from typing import Optional, Dict, Any, Union
from OpenSSL import crypto
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os
import traceback

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ConymAPI:
    def __init__(
            self,
            base_url: str,
            headers: Optional[Dict[str, str]] = None,
            cert: Optional[Union[str, tuple]] = None,
            extract_cert: bool = False,
            retries: int = 5,
            backoff_factor: float = 0.3,
    ):
        self.base_url = base_url
        self.headers = headers or {'Content-Type': 'application/json'}
        self.cert = cert

        if extract_cert and cert and isinstance(cert, tuple) and cert[0].endswith(".p12"):
            try:
                self.cert = self._convert_p12_to_pem(cert[0], bytes(cert[1], 'utf-8'))
            except Exception as e:
                logger.critical(f"Failed to extract cert from .p12 file: {e}")
                self.cert = None  # Prevent usage of an invalid cert

        self.session = requests.Session()
        retry_strategy = Retry(
            total=retries,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PUT", "DELETE"],
            backoff_factor=backoff_factor
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    @staticmethod
    def _convert_p12_to_pem(p12_path: str, password: Optional[bytes] = None) -> tuple:
        try:
            if not os.path.exists(p12_path):
                raise FileNotFoundError(f"File not found: {p12_path}")

            with open(p12_path, 'rb') as f:
                p12_data = f.read()

            p12 = crypto.load_pkcs12(p12_data, password)
            crt = crypto.dump_certificate(crypto.FILETYPE_PEM, p12.get_certificate())
            key = crypto.dump_privatekey(crypto.FILETYPE_PEM, p12.get_privatekey())

            crt_path = f"{p12_path}.crt"
            key_path = f"{p12_path}.key"

            with open(crt_path, "wb") as crt_file:
                crt_file.write(crt)
            with open(key_path, "wb") as key_file:
                key_file.write(key)

            return crt_path, key_path
        except Exception as e:
            logger.error(f"Failed to convert .p12 to .pem: {e}")
            raise

    def _safe_request(self, method: str, url: str, **kwargs) -> Optional[requests.Response]:
        try:
            response = self.session.request(method, url, headers=self.headers, cert=self.cert, **kwargs)
            response.raise_for_status()
            return response
        except requests.exceptions.SSLError as ssl_err:
            logger.error(f"SSL Error while accessing {url}: {ssl_err}")
        except requests.exceptions.ConnectionError as conn_err:
            logger.error(f"Connection Error while accessing {url}: {conn_err}")
        except requests.exceptions.RequestException as req_err:
            logger.error(f"Request Error for {method} {url}: {req_err}")
        except Exception as ex:
            logger.critical(f"Unhandled exception during request to {url}: {ex}\n{traceback.format_exc()}")
        return None

    def _handle_response(self, response: Optional[requests.Response]):
        if response is None:
            return None
        try:
            return response.json() if response.content else None
        except json.JSONDecodeError:
            logger.error("Failed to parse JSON response")
        except Exception as e:
            logger.error(f"Unexpected error during JSON handling: {e}")
        return None

    def pseudonym_list(self, skip: Optional[int] = None, limit: Optional[int] = None) -> Optional[Dict[str, Any]]:
        try:
            url = f"{self.base_url}/authenticate"
            params = {k: v for k, v in {'skip': skip, 'limit': limit}.items() if v is not None}
            response = self._safe_request("GET", url, params=params)
            return self._handle_response(response)
        except Exception as e:
            logger.error(f"Error in pseudonym_list: {e}")
            return None

    def register_pseudonym(self, pseudonym: str, history: int = 100, expiry: int = 30) -> bool:
        try:
            url = f"{self.base_url}/authenticate"
            data = {"pseudonym": pseudonym, "history": history, "expiry": expiry}
            response = self._safe_request("POST", url, json=data)
            return response is not None and response.status_code == 201
        except Exception as e:
            logger.error(f"Error in register_pseudonym: {e}")
            return False

    def get_authentication_status(self, pseudonym: str, auth_source: str) -> Optional[Dict[str, Any]]:
        try:
            url = f"{self.base_url}/authenticate/{pseudonym}"
            response = self._safe_request("GET", url, params={"authSource": auth_source})
            return self._handle_response(response)
        except Exception as e:
            logger.error(f"Error in get_authentication_status: {e}")
            return None

    def update_authentication_status(
            self,
            pseudonym: str,
            auth_distance: float,
            auth_source: str = 'default',
            timestamp: Optional[str] = None,
            decay_time: int = 300
    ) -> bool:
        try:
            url = f"{self.base_url}/authenticate/{pseudonym}"
            data = {
                "authDistance": auth_distance,
                "authSource": auth_source,
                "timestamp": timestamp,
                "decayTime": decay_time
            }
            response = self._safe_request("PUT", url, json=data)
            return response is not None and response.status_code == 200
        except Exception as e:
            logger.error(f"Error in update_authentication_status: {e}")
            return False

    def delete_pseudonym(self, pseudonym: str) -> bool:
        try:
            url = f"{self.base_url}/authenticate/{pseudonym}"
            response = self._safe_request("DELETE", url)
            return response is not None and response.status_code == 204
        except Exception as e:
            logger.error(f"Error in delete_pseudonym: {e}")
            return False

    def log_access(self, skip: Optional[int] = None, limit: Optional[int] = None) -> Optional[Dict[str, Any]]:
        try:
            url = f"{self.base_url}/log"
            params = {k: v for k, v in {'skip': skip, 'limit': limit}.items() if v is not None}
            response = self._safe_request("GET", url, params=params)
            return self._handle_response(response)
        except Exception as e:
            logger.error(f"Error in log_access: {e}")
            return None
