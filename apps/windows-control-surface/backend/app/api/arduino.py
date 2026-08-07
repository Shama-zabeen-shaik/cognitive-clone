"""Arduino UNO Q command API for device-initiated polling."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.services.arduino_channel import get_arduino_channel

router = APIRouter(prefix="/api/v1/devices/arduino", tags=["arduino"])


class ArduinoCommandRequest(BaseModel):
    command: Literal["pixels_state", "buzzer_once", "outputs_clear"]
    value: str | int = 0
    device_id: str = "unoq-01"


@router.post("/commands", status_code=202)
def enqueue_command(request: ArduinoCommandRequest) -> dict:
    return get_arduino_channel().enqueue(
        request.command,
        request.value,
        device_id=request.device_id,
    )


@router.get("/commands/next")
def next_command(device_id: str = "unoq-01") -> dict:
    return {"command": get_arduino_channel().poll(device_id)}
