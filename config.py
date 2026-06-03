"""Runtime configuration for the AURA continuous authentication server.

All deployment-specific values come from environment variables so the public
repository can be used without shipping credentials, private keys, or endpoint
details. See ``.env.example`` for a documented local-development setup.
"""

from __future__ import annotations

import os


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _float_env(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


redis_host = os.getenv("AURA_REDIS_HOST", "127.0.0.1")
redis_port = _int_env("AURA_REDIS_PORT", 6379)
redis_password = os.getenv("AURA_REDIS_PASSWORD")

certificate_based = _bool_env("AURA_CERTIFICATE_BASED", False)
use_conym = _bool_env("AURA_USE_CONYM", False)

tls = {
    "ca_cert": os.getenv("AURA_TLS_CA_CERT", "certificates/dev/ca.crt"),
    "server_cert": os.getenv("AURA_TLS_SERVER_CERT", "certificates/dev/server.crt"),
    "server_key": os.getenv("AURA_TLS_SERVER_KEY", "certificates/dev/server.key"),
}

conym = {
    "url": os.getenv("AURA_CONYM_URL", "https://conym.example.org/cocoa"),
    "cert": os.getenv("AURA_CONYM_CERT", tls["server_cert"]),
    "cert_key": os.getenv("AURA_CONYM_CERT_KEY", tls["server_key"]),
}

auth_threshold = _float_env("AURA_AUTH_THRESHOLD", 0.2)
threshold_save = _float_env("AURA_THRESHOLD_SAVE", 0.1)

models = {
    "sensor_acc": ("models/sensor_acc.class.pt", 256, 2, 4),
    "sensor_grav": ("models/sensor_grav.class.pt", 256, 2, 4),
    "sensor_magn": ("models/sensor_magn.class.pt", 256, 2, 4),
    "sensor_gyro": ("models/sensor_gyro.class.pt", 256, 2, 4),
    "sensor_accl": ("models/sensor_accl.class.pt", 256, 2, 4),
}

optional_ds = ["sensor_acc", "sensor_grav", "sensor_accl", "sensor_gyro", "sensor_magn"]
max_inferences = _int_env("AURA_MAX_INFERENCES", 10)

sensor_weights = {
    "sensor_acc": 3.0,
    "sensor_grav": 0.5,
    "sensor_accl": 1.0,
    "sensor_gyro": 2.0,
    "sensor_magn": 2.0,
}

persistence = {
    "host": os.getenv("AURA_MONGO_HOST", "127.0.0.1"),
    "port": _int_env("AURA_MONGO_PORT", 27017),
    "user": os.getenv("AURA_MONGO_USER", "aura-ca-server"),
    "password": os.getenv("AURA_MONGO_PASSWORD"),
    "database": os.getenv("AURA_MONGO_DATABASE", "aura_ca"),
    "collection": os.getenv("AURA_MONGO_COLLECTION", "behavior_fieldtest"),
    "collection_log": os.getenv("AURA_MONGO_COLLECTION_LOG", "behavior_decision_log"),
    "decision_log": os.getenv("AURA_MONGO_DECISION_LOG", "behavior_scores_log"),
}

client = {
    "intervals": [10, 10, 10, 30, 60],
    "certificateBased": certificate_based,
    "samplingHz": _int_env("AURA_CLIENT_SAMPLING_HZ", 20),
}

