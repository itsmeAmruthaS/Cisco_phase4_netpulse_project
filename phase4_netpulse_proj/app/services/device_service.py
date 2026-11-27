from __future__ import annotations

from _thread import LockType
from threading import Lock
from uuid import UUID

from app.events import create_offline_alert
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.repositories.protocol import DeviceRepository
from app.services.exceptions import DeviceAlreadyExistsError, DeviceNotFoundError


class DeviceService:
    def __init__(
        self, repository: DeviceRepository, lock: LockType | None = None
    ) -> None:
        self._repository = repository
        self._lock = lock or Lock()

    def register(self, data: DeviceCreate) -> DeviceResponse:
        with self._lock:
            if self._repository.get_device(data.device_id) is not None:
                raise DeviceAlreadyExistsError(f"Device {data.device_id} already exists")
            return self._repository.add_device(data)

    def list(self) -> list[DeviceResponse]:
        with self._lock:
            return self._repository.list_devices()

    def get(self, device_id: UUID) -> DeviceResponse:
        with self._lock:
            device = self._repository.get_device(device_id)
            if device is None:
                raise DeviceNotFoundError(f"Device {device_id} not found")
            return device

    def update_status(self, device_id: UUID, status: DeviceStatus) -> DeviceResponse:
        with self._lock:
            device = self._repository.get_device(device_id)
            if device is None:
                raise DeviceNotFoundError(f"Device {device_id} not found")
            updated = self._repository.update_status(device_id, status)
            if updated is None:
                raise DeviceNotFoundError(f"Device {device_id} not found")
            if device.status == DeviceStatus.online and status == DeviceStatus.offline:
                create_offline_alert(self._repository, device_id)
            return updated

    def list_alerts(self) -> list[AlertResponse]:
        with self._lock:
            return self._repository.list_alerts()
