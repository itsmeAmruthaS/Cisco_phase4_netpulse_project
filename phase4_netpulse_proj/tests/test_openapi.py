from fastapi.testclient import TestClient

from app.main import create_app
from app.models import DeviceCreate, StatusUpdate


def test_request_examples_and_error_responses_in_openapi():
    with TestClient(create_app(repository_backend="memory")) as client:
        schema = client.get("/openapi.json").json()

    schemas = schema["components"]["schemas"]
    device_example = schemas["DeviceCreate"]["examples"][0]
    status_example = schemas["StatusUpdate"]["examples"][0]
    assert set(device_example) == {"name", "device_type", "ip_address", "status"}
    assert DeviceCreate.model_validate(device_example).status.value == "online"
    assert StatusUpdate.model_validate(status_example).status.value == "offline"
    paths = schema["paths"]
    create = paths["/devices"]["post"]["responses"]
    get = paths["/devices/{device_id}"]["get"]["responses"]
    update = paths["/devices/{device_id}/status"]["patch"]["responses"]
    assert "201" in create and create["409"]["description"] == "Device already exists"
    assert "200" in get and get["404"]["description"] == "Device not found"
    assert "200" in update and update["404"]["description"] == "Device not found"
