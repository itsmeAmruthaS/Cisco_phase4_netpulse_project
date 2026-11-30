import os
import sqlite3
from contextlib import closing
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, IPvAnyAddress, StringConstraints

DATABASE_PATH = Path(
    os.environ.get("NETPULSE_DB_PATH", Path(__file__).resolve().parent.parent / "netpulse.sqlite3")
)

router = APIRouter(prefix="/devices", tags=["devices"])


class DeviceCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    ip_address: IPvAnyAddress


class Device(DeviceCreate):
    id: int = Field(gt=0)


def initialize_database() -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                ip_address TEXT NOT NULL UNIQUE
            )"""
        )


@router.get("", response_model=list[Device])
def list_devices() -> list[dict[str, str | int]]:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        rows = connection.execute(
            "SELECT id, name, ip_address FROM devices ORDER BY id"
        ).fetchall()
    return [{"id": row[0], "name": row[1], "ip_address": row[2]} for row in rows]


@router.post("", response_model=Device, status_code=status.HTTP_201_CREATED)
def create_device(device: DeviceCreate) -> dict[str, str | int | IPv4Address | IPv6Address]:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO devices (name, ip_address) VALUES (?, ?) ON CONFLICT(ip_address) DO NOTHING",
            (device.name, str(device.ip_address)),
        )
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=409, detail="A device with this IP address is already registered."
            )
        device_id = cursor.lastrowid
    if device_id is None:
        raise RuntimeError("Device insertion did not return an ID")
    return {"id": device_id, "name": device.name, "ip_address": device.ip_address}
