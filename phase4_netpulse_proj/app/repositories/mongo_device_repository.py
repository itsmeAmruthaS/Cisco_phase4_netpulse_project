from uuid import UUID

from pymongo import ReturnDocument
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.db.collections import (
    alert_from_document,
    alert_to_document,
    device_from_document,
    device_to_document,
)
from app.db.mongo import get_alerts_collection, get_devices_collection
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.services.exceptions import DeviceAlreadyExistsError


class MongoDeviceRepository:
    def __init__(
        self,
        db: Database,
        devices: Collection | None = None,
        alerts: Collection | None = None,
    ) -> None:
        self._devices = devices if devices is not None else get_devices_collection(db)
        self._alerts = alerts if alerts is not None else get_alerts_collection(db)

    def add_device(self, data: DeviceCreate) -> DeviceResponse:
        document = device_to_document(data)
        try:
            self._devices.insert_one(document)
        except DuplicateKeyError as exc:
            raise DeviceAlreadyExistsError(
                f"Device {data.device_id} already exists"
            ) from exc
        return device_from_document(document)

    def list_devices(self) -> list[DeviceResponse]:
        return [device_from_document(doc) for doc in self._devices.find({})]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        document = self._devices.find_one({"device_id": str(device_id)})
        return device_from_document(document) if document is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        document = self._devices.find_one_and_update(
            {"device_id": str(device_id)},
            {"$set": {"status": status.value}},
            return_document=ReturnDocument.AFTER,
        )
        return device_from_document(document) if document is not None else None

    def save_alert(self, alert: AlertResponse) -> None:
        self._alerts.insert_one(alert_to_document(alert))

    def list_alerts(self) -> list[AlertResponse]:
        return [
            alert_from_document(doc)
            for doc in self._alerts.find({}).sort("timestamp", 1)
        ]
