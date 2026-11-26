from ipaddress import IPv4Address
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.models import DeviceCreate, DeviceStatus, DeviceType
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService


@pytest.fixture
def service() -> DeviceService:
    return DeviceService(InMemoryDeviceRepository())


@pytest.fixture
def device_data() -> DeviceCreate:
    return DeviceCreate(
        device_id=uuid4(),
        name="router",
        device_type=DeviceType.router,
        ip_address=IPv4Address("192.0.2.1"),
    )


def test_registration(service: DeviceService, device_data: DeviceCreate):
    device = service.register(device_data)
    assert device.device_id == device_data.device_id
    assert device.status == DeviceStatus.online
    assert service.get(device_data.device_id) == device
    assert service.list() == [device]


def test_duplicate_id_raises_error(service: DeviceService, device_data: DeviceCreate):
    device = service.register(device_data)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device_data.model_copy(update={"name": "replacement"}))
    assert service.get(device_data.device_id) == device


def test_missing_device_raises_domain_error_and_does_not_invoke_hook(service: DeviceService, monkeypatch):
    hook = Mock()
    monkeypatch.setattr("app.services.device_service.create_offline_alert", hook)
    device_id = uuid4()
    with pytest.raises(DeviceNotFoundError):
        service.get(device_id)
    with pytest.raises(DeviceNotFoundError):
        service.update_status(device_id, DeviceStatus.offline)
    hook.assert_not_called()


def test_initial_offline_registration_has_no_alert(service: DeviceService, device_data: DeviceCreate):
    device = service.register(device_data.model_copy(update={"status": DeviceStatus.offline}))
    assert device.status == DeviceStatus.offline
    assert service.list_alerts() == []


def test_online_to_offline_creates_one_alert(service: DeviceService, device_data: DeviceCreate):
    device = service.register(device_data)
    assert service.update_status(device.device_id, DeviceStatus.offline).status == DeviceStatus.offline
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert "online to offline" in alerts[0].message
    assert alerts[0].timestamp.utcoffset().total_seconds() == 0


def test_repeated_offline_update_does_not_create_another_alert(
    service: DeviceService, device_data: DeviceCreate
):
    device = service.register(device_data)
    service.update_status(device.device_id, DeviceStatus.offline)
    first_alerts = service.list_alerts()
    assert len(first_alerts) == 1
    assert service.update_status(device.device_id, DeviceStatus.offline).status == DeviceStatus.offline
    assert service.list_alerts() == first_alerts
