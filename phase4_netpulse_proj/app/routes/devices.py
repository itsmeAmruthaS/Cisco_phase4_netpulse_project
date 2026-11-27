from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AlertResponse, DeviceCreate, DeviceResponse, HealthResponse, StatusUpdate
from app.repositories.mysql_device_repository import MySqlDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

router = APIRouter()


def get_service(
    request: Request, db: Session = Depends(get_db)
) -> DeviceService:
    if request.app.state.repository_backend == "mysql":
        return DeviceService(
            MySqlDeviceRepository(db), lock=request.app.state.device_service_lock
        )
    return request.app.state.device_service


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device already exists"}},
)
def create_device(
    data: DeviceCreate, service: DeviceService = Depends(get_service)
) -> DeviceResponse:
    try:
        return service.register(data)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail="Device already exists") from exc


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(service: DeviceService = Depends(get_service)) -> list[DeviceResponse]:
    return service.list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def get_device(
    device_id: UUID, service: DeviceService = Depends(get_service)
) -> DeviceResponse:
    try:
        return service.get(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Device not found") from exc


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def update_device_status(
    device_id: UUID,
    data: StatusUpdate,
    service: DeviceService = Depends(get_service),
) -> DeviceResponse:
    try:
        return service.update_status(device_id, data.status)
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Device not found") from exc


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: DeviceService = Depends(get_service)) -> list[AlertResponse]:
    return service.list_alerts()
