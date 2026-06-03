from types import SimpleNamespace

from app import compute_device_id, create_app, validate_device_info


class FakeCollection:
    def __init__(self):
        self.documents = []

    def insert_one(self, document):
        self.documents.append(document)
        return SimpleNamespace(inserted_id="fake-id")


class FakeDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        self.collections.setdefault(name, FakeCollection())
        return self.collections[name]


class FakeMongoClient:
    def __init__(self):
        self.databases = {}

    def __getitem__(self, name):
        self.databases.setdefault(name, FakeDatabase())
        return self.databases[name]


class FakeAuth:
    def get_pseudonyms(self):
        return {"known-device"}

    def is_up(self):
        return True

    def is_authenticated(self, pseudonym):
        return {"pseudonym": pseudonym, "authenticated": True}

    def perform_authentication(self, pseudonym, embeddings):
        return True, {"overall": 0.1, "received": sorted(embeddings)}


def test_device_id_validation_roundtrip():
    device_secret = "local-test-secret"
    device_id = compute_device_id(device_secret)

    assert validate_device_info(device_id, device_secret) == device_id


def test_persist_records_pseudonymous_experiment_data():
    mongo = FakeMongoClient()
    app = create_app(_test_config(), auth_module=FakeAuth(), mongo_client=mongo)
    device_secret = "persist-secret"
    device_id = compute_device_id(device_secret)

    response = app.test_client().post(
        "/persist",
        json={
            "deviceId": device_id,
            "deviceSecret": device_secret,
            "timestamp": 123,
            "sessionId": "session-1",
            "legitimate": True,
            "data": {"sensor_acc": [1, 2, 3]},
            "durations": {"sensor_acc": 10},
        },
    )

    assert response.status_code == 200
    documents = mongo["aura_ca"]["behavior_fieldtest"].documents
    assert documents == [
        {
            "pseudonym": device_id,
            "legitimate": True,
            "timestamp": 123,
            "sessionId": "session-1",
            "data": {"sensor_acc": [1, 2, 3]},
            "durations": {"sensor_acc": 10},
        }
    ]


def test_authenticate_logs_result_and_scores():
    mongo = FakeMongoClient()
    app = create_app(_test_config(), auth_module=FakeAuth(), mongo_client=mongo)
    device_secret = "auth-secret"
    device_id = compute_device_id(device_secret)

    response = app.test_client().post(
        "/authenticate",
        data={
            "deviceId": device_id,
            "deviceSecret": device_secret,
            "embeddings": '{"sensor_acc": [0.1, 0.2]}',
        },
    )

    assert response.status_code == 200
    assert response.get_json()["authResult"] == "True"
    assert len(mongo["aura_ca"]["behavior_decision_log"].documents) == 1
    assert len(mongo["aura_ca"]["behavior_scores_log"].documents) == 1


def _test_config():
    return SimpleNamespace(
        certificate_based=False,
        client={"intervals": [10], "certificateBased": False, "samplingHz": 20},
        persistence={
            "database": "aura_ca",
            "collection": "behavior_fieldtest",
            "collection_log": "behavior_decision_log",
            "decision_log": "behavior_scores_log",
        },
    )
