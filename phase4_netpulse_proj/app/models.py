from datetime import datetime
from enum import Enum
from ipaddress import IPv4Address
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class DeviceType(str, Enum):
    router = "router"
    switch = "switch"
    server = "server"


class DeviceStatus(str, Enum):
    online = "online"
    offline = "offline"


class DeviceCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "examples": [{
                "name": "core-router",
                "device_type": "router",
                "ip_address": "192.0.2.1",
                "status": "online",
            }]
        },
    )

    device_id: UUID = Field(default_factory=uuid4)
    name: str = Field(min_length=1, max_length=100)
    device_type: DeviceType
    ip_address: IPv4Address
    location: str | None = Field(default=None, max_length=100)
    status: DeviceStatus = DeviceStatus.online


class StatusUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"status": "offline"}]},
    )

    status: DeviceStatus


class DeviceResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    device_id: UUID
    name: str
    device_type: DeviceType
    ip_address: IPv4Address
    location: str | None = None
    status: DeviceStatus


class AlertResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    device_id: UUID
    message: str
    timestamp: datetime


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
