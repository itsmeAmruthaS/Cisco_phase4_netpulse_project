from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Alert, Device
from app.db.session import Base
from app.models import AlertResponse, DeviceCreate, DeviceStatus
from app.repositories.mysql_device_repository import MySqlDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceService


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def device_data():
    return DeviceCreate(
        device_id=uuid4(),
        name="router",
        device_type="router",
        ip_address="192.0.2.1",
    )


def test_mysql_repository_implements_device_and_alert_operations(db_session, device_data):
    repository = MySqlDeviceRepository(db_session)

    created = repository.add_device(device_data)
    assert created.device_id == device_data.device_id
    assert created.name == "router"
    assert repository.get_device(created.device_id) == created
    assert repository.list_devices() == [created]

    updated = repository.update_status(created.device_id, DeviceStatus.offline)
    assert updated is not None
    assert updated.status == DeviceStatus.offline
    assert repository.update_status(uuid4(), DeviceStatus.offline) is None

    alert = AlertResponse(
        device_id=created.device_id,
        message="Device went offline",
        timestamp=datetime.now(timezone.utc),
    )
    repository.save_alert(alert)
    saved_alerts = repository.list_alerts()
    assert len(saved_alerts) == 1
    assert saved_alerts[0].model_dump() == alert.model_dump()
    assert saved_alerts[0].timestamp.tzinfo == timezone.utc


def test_mysql_repository_round_trips_optional_location(db_session, device_data):
    repository = MySqlDeviceRepository(db_session)
    with_location = device_data.model_copy(update={"location": "Building A"})

    created = repository.add_device(with_location)

    assert created.location == "Building A"
    assert repository.get_device(created.device_id).location == "Building A"


def test_duplicate_device_rolls_back_and_raises_domain_error(db_session, device_data):
    repository = MySqlDeviceRepository(db_session)
    repository.add_device(device_data)

    with pytest.raises(DeviceAlreadyExistsError):
        repository.add_device(device_data)

    assert db_session.query(Device).count() == 1
    assert db_session.query(Alert).count() == 0
    assert db_session.is_active


def test_device_service_with_database_repository_handles_duplicates_and_alert_transition(
    db_session, device_data
):
    service = DeviceService(MySqlDeviceRepository(db_session))
    device = service.register(device_data)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device_data)

    assert service.update_status(device.device_id, DeviceStatus.offline).status == "offline"
    assert service.update_status(device.device_id, DeviceStatus.offline).status == "offline"
    assert len(service.list_alerts()) == 1


def test_unrelated_integrity_error_rolls_back_without_misreporting_duplicate(db_session):
    repository = MySqlDeviceRepository(db_session)
    invalid_alert = AlertResponse(
        device_id=uuid4(),
        message="invalid reference",
        timestamp=datetime.now(timezone.utc),
    )

    with pytest.raises(IntegrityError):
        repository.save_alert(invalid_alert)

    assert db_session.is_active
    assert db_session.query(Alert).count() == 0


def test_mysql_repository_is_selected_by_route_dependency():
    from fastapi.testclient import TestClient
    from sqlalchemy.pool import StaticPool

    from app.db.session import get_db
    from app.main import create_app

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    application = create_app(repository_backend="mysql")

    def override_get_db():
        with Session(engine) as db:
            yield db

    application.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(application) as client:
            created = client.post(
                "/devices",
                json={
                    "name": "switch",
                    "device_type": "switch",
                    "ip_address": "192.0.2.2",
                },
            )
            assert created.status_code == 201
            device_id = created.json()["device_id"]
            updated = client.patch(
                f"/devices/{device_id}/status", json={"status": "offline"}
            )
            assert updated.status_code == 200
            assert updated.json()["status"] == "offline"
            alerts = client.get("/alerts")
            assert alerts.status_code == 200
            assert len(alerts.json()) == 1
            assert alerts.json()[0]["device_id"] == device_id
    finally:
        application.dependency_overrides.clear()
        engine.dispose()
