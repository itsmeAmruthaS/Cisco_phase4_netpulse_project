from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from ipaddress import IPv4Address
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import DeviceCreate, DeviceStatus, DeviceType


@pytest.fixture
def client():
    with TestClient(create_app(repository_backend="memory")) as test_client:
        yield test_client


def test_health_and_openapi_routes(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    paths = client.get("/openapi.json").json()["paths"]
    operations = {(method.upper(), path) for path, methods in paths.items() for method in methods}
    assert operations == {
        ("POST", "/devices"),
        ("GET", "/devices"),
        ("GET", "/devices/{device_id}"),
        ("PATCH", "/devices/{device_id}/status"),
        ("GET", "/alerts"),
        ("GET", "/health"),
    }


def test_root_redirects_to_swagger_ui(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.url.path == "/docs"


def test_swagger_ui_uses_local_assets(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "/swagger-assets/swagger-ui-bundle.js" in response.text
    assert "/swagger-assets/swagger-ui.css" in response.text
    assert "cdn.jsdelivr.net" not in response.text
    for asset in ("swagger-ui-bundle.js", "swagger-ui.css", "favicon-32x32.png"):
        assert client.get(f"/swagger-assets/{asset}").status_code == 200


@pytest.mark.parametrize("device_type", ["router", "switch", "server"])
def test_register_and_get_device(client, device_type):
    response = client.post(
        "/devices",
        json={"name": "  device  ", "device_type": device_type, "ip_address": "192.0.2.1"},
    )
    assert response.status_code == 201
    device = response.json()
    assert device["name"] == "device"
    assert set(device) == {
        "device_id",
        "name",
        "device_type",
        "ip_address",
        "location",
        "status",
    }
    assert device["location"] is None
    assert device["device_type"] == device_type
    assert device["ip_address"] == "192.0.2.1"
    assert device["status"] == "online"
    assert client.get(f"/devices/{device['device_id']}").json() == device
    assert client.get("/devices").json() == [device]
    assert client.get("/alerts").json() == []


def test_optional_location_round_trips_through_api(client):
    response = client.post(
        "/devices",
        json={
            "name": "edge-switch",
            "device_type": "switch",
            "ip_address": "192.0.2.3",
            "location": "Building A",
        },
    )

    assert response.status_code == 201
    assert response.json()["location"] == "Building A"


def test_offline_transition_calls_alert_hook(client, monkeypatch):
    hook = Mock()
    monkeypatch.setattr("app.services.device_service.create_offline_alert", hook)
    device = client.post(
        "/devices",
        json={"name": "switch", "device_type": "switch", "ip_address": "192.0.2.2", "status": "offline"},
    ).json()
    url = f"/devices/{device['device_id']}/status"
    assert client.get("/alerts").json() == []
    assert client.patch(url, json={"status": "offline"}).json()["status"] == "offline"
    hook.assert_not_called()
    updated = client.patch(url, json={"status": "online"}).json()
    assert updated == {**device, "status": "online"}
    assert client.get("/alerts").json() == []
    assert client.patch(url, json={"status": "offline"}).json()["status"] == "offline"
    assert hook.call_count == 1
    assert str(hook.call_args.args[1]) == device["device_id"]
    assert hook.call_args.args[0].get_device(hook.call_args.args[1]).status == DeviceStatus.offline
    client.patch(url, json={"status": "offline"})
    assert hook.call_count == 1
    client.patch(url, json={"status": "online"})
    client.patch(url, json={"status": "offline"})
    assert hook.call_count == 2
    assert client.get("/alerts").json() == []


def test_offline_alerts_are_recorded_only_for_transitions(client):
    response = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.1"},
    )
    assert response.status_code == 201
    device_id = response.json()["device_id"]
    path = f"/devices/{device_id}/status"
    before = datetime.now(timezone.utc)
    for _ in range(2):
        assert client.patch(path, json={"status": "offline"}).json()["status"] == "offline"
    after = datetime.now(timezone.utc)
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    alert = alerts[0]
    assert set(alert) == {"device_id", "message", "timestamp"}
    assert alert["device_id"] == device_id
    assert "online to offline" in alert["message"]
    timestamp = datetime.fromisoformat(alert["timestamp"].replace("Z", "+00:00"))
    assert timestamp.utcoffset().total_seconds() == 0
    assert before <= timestamp <= after

    offline = client.post(
        "/devices",
        json={"name": "server", "device_type": "server", "ip_address": "192.0.2.2", "status": "offline"},
    )
    assert offline.status_code == 201
    assert client.patch(
        f"/devices/{offline.json()['device_id']}/status", json={"status": "offline"}
    ).status_code == 200
    assert len(client.get("/alerts").json()) == 1
    assert client.patch(path, json={"status": "online"}).status_code == 200
    assert client.patch(path, json={"status": "offline"}).status_code == 200
    assert len(client.get("/alerts").json()) == 2


def test_duplicate_device_id_returns_conflict(client):
    device_id = str(uuid4())
    data = {"device_id": device_id, "name": "server", "device_type": "server", "ip_address": "192.0.2.3"}
    response = client.post("/devices", json=data)
    assert response.status_code == 201
    assert response.json()["device_id"] == device_id
    assert client.post("/devices", json={**data, "name": "other"}).status_code == 409
    assert client.get(f"/devices/{device_id}").json()["name"] == "server"


def test_invalid_requests_and_missing_devices(client):
    for data in [
        {"name": " ", "device_type": "router", "ip_address": "192.0.2.1"},
        {"name": "r", "device_type": "firewall", "ip_address": "192.0.2.1"},
        {"name": "r", "device_type": "router", "ip_address": "192.0.2.1", "status": "unknown"},
        {"name": "r", "device_type": "router", "ip_address": "192.0.2.1", "extra": True},
        {"device_type": "router", "ip_address": "192.0.2.1"},
        {"name": "r", "device_type": "router"},
        {"name": "r", "device_type": "router", "ip_address": "256.0.0.1"},
        {"name": "r", "device_type": "router", "ip_address": "2001:db8::1"},
        {"name": "r", "device_type": "router", "ip_address": "not-an-address"},
        {"name": "r", "type": "router", "ip_address": "192.0.2.1"},
    ]:
        assert client.post("/devices", json=data).status_code == 422
    missing = str(uuid4())
    assert client.get(f"/devices/{missing}").status_code == 404
    assert client.patch(f"/devices/{missing}/status", json={"status": "offline"}).status_code == 404
    assert client.get("/devices/not-a-uuid").status_code == 422
    assert client.patch(f"/devices/{missing}/status", json={"status": "unknown"}).status_code == 422
    assert client.get("/devices").json() == []
    assert client.get("/alerts").json() == []


def test_application_instances_have_independent_stores(client):
    assert client.post(
        "/devices", json={"name": "server", "device_type": "server", "ip_address": "192.0.2.3"}
    ).status_code == 201
    with TestClient(create_app(repository_backend="memory")) as other_client:
        assert other_client.get("/devices").json() == []
        assert other_client.get("/alerts").json() == []


def test_storage_survives_client_sessions_but_not_new_application():
    app = create_app(repository_backend="memory")
    with TestClient(app) as first_client:
        response = first_client.post(
            "/devices",
            json={"name": "server", "device_type": "server", "ip_address": "192.0.2.3"},
        )
        assert response.status_code == 201
        device_id = response.json()["device_id"]
        assert first_client.patch(
            f"/devices/{device_id}/status", json={"status": "offline"}
        ).status_code == 200
    with TestClient(app) as second_client:
        assert second_client.get(f"/devices/{device_id}").json()["status"] == "offline"
        assert len(second_client.get("/alerts").json()) == 1
    with TestClient(create_app(repository_backend="memory")) as restarted_client:
        assert restarted_client.get("/devices").json() == []
        assert restarted_client.get("/alerts").json() == []


def test_concurrent_offline_updates_call_hook_once(monkeypatch):
    hook = Mock()
    monkeypatch.setattr("app.services.device_service.create_offline_alert", hook)
    service = create_app(repository_backend="memory").state.device_service
    device = service.register(
        DeviceCreate(name="router", device_type=DeviceType.router, ip_address=IPv4Address("192.0.2.1"))
    )
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(
            lambda _: service.update_status(device.device_id, DeviceStatus.offline),
            range(20),
        ))
    assert all(result.status == DeviceStatus.offline for result in results)
    assert hook.call_count == 1
