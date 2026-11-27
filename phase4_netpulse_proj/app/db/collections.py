from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from pymongo import ASCENDING
from pymongo.database import Database

from app.db.mongo import get_alerts_collection, get_devices_collection
from app.models import AlertResponse, DeviceCreate, DeviceResponse


def ensure_indexes(db: Database) -> None:
    get_devices_collection(db).create_index(
        [("device_id", ASCENDING)], unique=True
    )
    alerts = get_alerts_collection(db)
    alerts.create_index([("device_id", ASCENDING)])
    alerts.create_index([("timestamp", ASCENDING)])


def device_to_document(device: DeviceCreate | DeviceResponse) -> dict[str, Any]:
    return device.model_dump(mode="json")


def device_from_document(document: dict[str, Any]) -> DeviceResponse:
    payload = {key: value for key, value in document.items() if key != "_id"}
    payload.setdefault("location", None)
    return DeviceResponse.model_validate(payload)


def alert_to_document(alert: AlertResponse) -> dict[str, Any]:
    payload = alert.model_dump(mode="json")
    timestamp = alert.timestamp
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    payload["timestamp"] = timestamp.astimezone(timezone.utc)
    return payload


def alert_from_document(document: dict[str, Any]) -> AlertResponse:
    payload = {key: value for key, value in document.items() if key != "_id"}
    payload["device_id"] = UUID(str(payload["device_id"]))
    timestamp = payload["timestamp"]
    if timestamp.tzinfo is None:
        payload["timestamp"] = timestamp.replace(tzinfo=timezone.utc)
    else:
        payload["timestamp"] = timestamp.astimezone(timezone.utc)
    return AlertResponse.model_validate(payload)
