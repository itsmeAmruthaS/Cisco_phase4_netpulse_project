from datetime import timezone
from uuid import uuid4

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.db.models import Alert, Device
from app.db.session import Base


def test_orm_models_create_expected_tables_and_constraints():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    inspector = inspect(engine)
    device_columns = {column["name"] for column in inspector.get_columns("devices")}
    alert_columns = {column["name"] for column in inspector.get_columns("alerts")}

    assert {
        "device_id",
        "name",
        "device_type",
        "ip_address",
        "status",
        "created_at",
        "updated_at",
    } <= device_columns
    assert {"id", "device_id", "message", "timestamp"} <= alert_columns
    assert any(index["name"] == "ix_devices_device_id" and index["unique"]
               for index in inspector.get_indexes("devices"))
    assert any(
        foreign_key["referred_table"] == "devices"
        and foreign_key["referred_columns"] == ["device_id"]
        for foreign_key in inspector.get_foreign_keys("alerts")
    )


def test_orm_models_persist_device_and_related_alert():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    device_id = uuid4()

    with Session(engine) as db:
        device = Device(
            device_id=device_id,
            name="router",
            device_type="router",
            ip_address="192.0.2.1",
            status="offline",
        )
        db.add(device)
        db.flush()
        alert = Alert(device_id=device_id, message="Device went offline")
        db.add(alert)
        db.flush()
        created_at = device.created_at
        updated_at = device.updated_at
        alert_timestamp = alert.timestamp
        db.commit()

        assert alert.id is not None
        assert created_at.tzinfo == timezone.utc
        assert updated_at.tzinfo == timezone.utc
        assert alert_timestamp.tzinfo == timezone.utc
        assert alert.device.device_id == device_id
