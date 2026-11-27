from datetime import datetime, timezone
from ipaddress import IPv4Address
from uuid import uuid4

from app.models import AlertResponse, DeviceCreate, DeviceStatus, DeviceType
from app.repositories.device_repository import InMemoryDeviceRepository


def test_device_storage_is_isolated_from_callers():
    repository = InMemoryDeviceRepository()
    data = DeviceCreate(
        name="router", device_type=DeviceType.router, ip_address=IPv4Address("192.0.2.1")
    )
    created = repository.add_device(data)
    device_id = created.device_id
    object.__setattr__(data.ip_address, "_ip", 0)
    object.__setattr__(created.ip_address, "_ip", 1)

    retrieved = repository.get_device(device_id)
    assert retrieved is not None
    assert str(retrieved.ip_address) == "192.0.2.1"
    object.__setattr__(retrieved.ip_address, "_ip", 2)
    listed = repository.list_devices()
    object.__setattr__(listed[0].ip_address, "_ip", 3)
    listed.clear()

    updated = repository.update_status(device_id, DeviceStatus.offline)
    assert updated is not None
    assert updated.status == DeviceStatus.offline
    assert str(updated.ip_address) == "192.0.2.1"
    object.__setattr__(updated.ip_address, "_ip", 4)
    stored = repository.get_device(device_id)
    assert stored is not None
    assert str(stored.ip_address) == "192.0.2.1"
    assert stored.status == DeviceStatus.offline
    missing = uuid4()
    assert repository.get_device(missing) is None
    assert repository.update_status(missing, DeviceStatus.online) is None


def test_alerts_are_copied_and_repositories_are_independent():
    repository = InMemoryDeviceRepository()
    other = InMemoryDeviceRepository()
    alert = AlertResponse(device_id=uuid4(), message="offline", timestamp=datetime.now(timezone.utc))
    repository.save_alert(alert)
    object.__setattr__(alert, "message", "changed")
    alerts = repository.list_alerts()
    assert alerts[0].message == "offline"
    object.__setattr__(alerts[0], "message", "changed again")
    alerts.clear()
    assert repository.list_alerts()[0].message == "offline"
    assert other.list_devices() == []
    assert other.list_alerts() == []
