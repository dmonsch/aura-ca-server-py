import importlib

import config


def test_config_reads_secret_values_from_environment(monkeypatch):
    monkeypatch.setenv("AURA_REDIS_PASSWORD", "redis-from-env")
    monkeypatch.setenv("AURA_MONGO_PASSWORD", "mongo-from-env")
    reloaded = importlib.reload(config)

    assert reloaded.redis_password == "redis-from-env"
    assert reloaded.persistence["password"] == "mongo-from-env"
