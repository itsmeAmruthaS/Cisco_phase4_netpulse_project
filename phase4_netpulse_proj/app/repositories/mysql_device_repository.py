from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Alert, Device
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus, DeviceType
from app.services.exceptions import DeviceAlreadyExistsError


def _is_duplicate_key(error: IntegrityError) -> bool:
    original = error.orig
    error_code = original.args[0] if original.args else None
    message = str(original).lower()
    return error_code == 1062 or "duplicate entry" in message or "unique constraint" in message


class MySqlDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_device(self, data: DeviceCreate) -> DeviceResponse:
        device = Device(
            device_id=data.device_id,
            name=data.name,
            device_type=data.device_type.value,
            ip_address=str(data.ip_address),
            location=data.location,
            status=data.status.value,
        )
        self._session.add(device)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            if _is_duplicate_key(exc):
                raise DeviceAlreadyExistsError(
                    f"Device {data.device_id} already exists"
                ) from exc
            raise
        except Exception:
            self._session.rollback()
            raise
        return self._to_device_response(device)

    def list_devices(self) -> list[DeviceResponse]:
        try:
            devices = self._session.scalars(select(Device)).all()
        except Exception:
            self._session.rollback()
            raise
        return [self._to_device_response(device) for device in devices]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        try:
            device = self._session.get(Device, device_id)
        except Exception:
            self._session.rollback()
            raise
        return self._to_device_response(device) if device is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        try:
            device = self._session.get(Device, device_id)
            if device is None:
                return None
            device.status = status.value
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return self._to_device_response(device)

    def save_alert(self, alert: AlertResponse) -> None:
        row = Alert(
            device_id=alert.device_id,
            message=alert.message,
            timestamp=_as_utc(alert.timestamp),
        )
        self._session.add(row)
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

    def list_alerts(self) -> list[AlertResponse]:
        try:
            alerts = self._session.scalars(select(Alert).order_by(Alert.id)).all()
        except Exception:
            self._session.rollback()
            raise
        return [
            AlertResponse(
                device_id=alert.device_id,
                message=alert.message,
                timestamp=_as_utc(alert.timestamp),
            )
            for alert in alerts
        ]

    @staticmethod
    def _to_device_response(device: Device) -> DeviceResponse:
        return DeviceResponse(
            device_id=device.device_id,
            name=device.name,
            device_type=DeviceType(device.device_type),
            ip_address=device.ip_address,
            location=device.location,
            status=DeviceStatus(device.status),
        ).model_copy(deep=True)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
