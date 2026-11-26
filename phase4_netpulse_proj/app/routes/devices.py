from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, HealthResponse, StatusUpdate
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

router = APIRouter()


def get_service(request: Request) -> DeviceService:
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
def create_device(data: DeviceCreate, request: Request) -> DeviceResponse:
    try:
        return get_service(request).register(data)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail="Device already exists") from exc


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(request: Request) -> list[DeviceResponse]:
    return get_service(request).list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def get_device(device_id: UUID, request: Request) -> DeviceResponse:
    try:
        return get_service(request).get(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Device not found") from exc


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def update_device_status(device_id: UUID, data: StatusUpdate, request: Request) -> DeviceResponse:
    try:
        return get_service(request).update_status(device_id, data.status)
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Device not found") from exc


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(request: Request) -> list[AlertResponse]:
    return get_service(request).list_alerts()
