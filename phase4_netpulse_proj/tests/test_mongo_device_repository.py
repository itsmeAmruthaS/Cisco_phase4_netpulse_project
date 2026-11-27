from copy import deepcopy
from datetime import datetime, timezone
from ipaddress import IPv4Address
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.db.collections import device_from_document, ensure_indexes
from app.main import create_app
from app.models import AlertResponse, DeviceCreate, DeviceStatus
from app.repositories.mongo_device_repository import MongoDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceService


class FakeCursor:
    def __init__(self, documents):
        self._documents = documents

    def sort(self, key, direction):
        self._documents.sort(
            key=lambda document: document[key], reverse=direction < 0
        )
        return self

    def __iter__(self):
        return iter(self._documents)


class FakeCollection:
    def __init__(self):
        self.documents = []
        self.indexes = []

    def create_index(self, keys, **kwargs):
        self.indexes.append((keys, kwargs))
        return "_".join(f"{key}_{direction}" for key, direction in keys)

    def insert_one(self, document):
        if "device_id" in document and any(
            current.get("device_id") == document["device_id"]
            for current in self.documents
        ):
            raise DuplicateKeyError("duplicate device_id")
        self.documents.append({**deepcopy(document), "_id": object()})

    def find(self, query):
        return FakeCursor(deepcopy(self.documents))

    def find_one(self, query):
        return next(
            (
                deepcopy(document)
                for document in self.documents
                if all(document.get(key) == value for key, value in query.items())
            ),
            None,
        )

    def find_one_and_update(self, query, update, return_document):
        assert return_document == ReturnDocument.AFTER
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                document.update(update["$set"])
                return deepcopy(document)
        return None


class FakeDatabase:
    def __init__(self):
        self.collections = {
            "devices": FakeCollection(),
            "alerts": FakeCollection(),
        }

    def __getitem__(self, name):
        return self.collections[name]


class FakeMongoClient:
    def __init__(self):
        self.database = FakeDatabase()
        self.closed = False

    def __getitem__(self, name):
        assert name == "netpulse_db"
        return self.database

    def close(self):
        self.closed = True


@pytest.fixture
def repository():
    database = FakeDatabase()
    return MongoDeviceRepository(database), database


@pytest.fixture
def device_data():
    return DeviceCreate(
        device_id=uuid4(),
        name="router",
        device_type="router",
        ip_address=IPv4Address("192.0.2.1"),
        location="Building A",
    )


def test_mongo_repository_supports_device_and_alert_operations(repository, device_data):
    repo, _ = repository
    created = repo.add_device(device_data)

    assert created.device_id == device_data.device_id
    assert created.location == "Building A"
    assert repo.get_device(created.device_id) == created
    assert repo.list_devices() == [created]

    updated = repo.update_status(created.device_id, DeviceStatus.offline)
    assert updated is not None
    assert updated.status == DeviceStatus.offline
    assert repo.update_status(uuid4(), DeviceStatus.offline) is None

    alert = AlertResponse(
        device_id=created.device_id,
        message="Device went offline",
        timestamp=datetime.now(timezone.utc),
    )
    repo.save_alert(alert)
    saved_alerts = repo.list_alerts()
    assert len(saved_alerts) == 1
    assert saved_alerts[0] == alert
    assert saved_alerts[0].timestamp.utcoffset().total_seconds() == 0


def test_mongo_repository_converts_duplicate_key_to_domain_error(repository, device_data):
    repo, _ = repository
    repo.add_device(device_data)

    with pytest.raises(DeviceAlreadyExistsError):
        repo.add_device(device_data)


def test_old_device_documents_default_location_and_hide_mongo_id():
    device = DeviceCreate(
        device_id=uuid4(),
        name="legacy",
        device_type="switch",
        ip_address="192.0.2.2",
    )
    payload = device.model_dump(mode="json")
    payload.pop("location")
    response = device_from_document({**payload, "_id": object()})

    assert response.location is None
    assert "_id" not in response.model_dump()


def test_indexes_are_created_idempotently(repository):
    _, db = repository
    ensure_indexes(db)
    ensure_indexes(db)

    assert db["devices"].indexes == [
        ([("device_id", 1)], {"unique": True}),
        ([("device_id", 1)], {"unique": True}),
    ]
    assert db["alerts"].indexes == [
        ([("device_id", 1)], {}),
        ([("timestamp", 1)], {}),
        ([("device_id", 1)], {}),
        ([("timestamp", 1)], {}),
    ]


def test_service_transition_creates_one_alert(repository, device_data):
    repo, _ = repository
    service = DeviceService(repo)
    device = service.register(device_data)

    service.update_status(device.device_id, DeviceStatus.offline)
    service.update_status(device.device_id, DeviceStatus.offline)

    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id


def test_mongo_backend_initializes_indexes_and_closes_client(monkeypatch):
    import app.main as main

    client = FakeMongoClient()
    monkeypatch.setattr(main, "create_mongo_client", lambda: client)

    with TestClient(create_app(repository_backend="mongo")) as test_client:
        assert client.database.collections["devices"].indexes[0] == (
            [("device_id", 1)],
            {"unique": True},
        )
        created = test_client.post(
            "/devices",
            json={
                "name": "router",
                "device_type": "router",
                "ip_address": "192.0.2.1",
            },
        )
        assert created.status_code == 201
        device_id = created.json()["device_id"]

        assert test_client.patch(
            f"/devices/{device_id}/status", json={"status": "offline"}
        ).status_code == 200
        assert test_client.patch(
            f"/devices/{device_id}/status", json={"status": "offline"}
        ).status_code == 200
        alerts = test_client.get("/alerts")
        assert alerts.status_code == 200
        assert len(alerts.json()) == 1

    assert client.closed
