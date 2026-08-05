"""Android phone device channel: WS /api/v1/devices/phone/ws for
registration/events/commands/acks, plus REST endpoints the dashboard's dev
controls and diagnostics screen use to drive it."""

from __future__ import annotations

import contextlib
import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.device_protocol import (
    CommandAckIn,
    CommandDispatchRequest,
    HeartbeatFrame,
    PhoneCommandStatus,
    PhoneDeviceState,
    PhoneEventBatch,
    PhoneEventEnvelope,
    PhoneRegistration,
)
from app.services.device_channel import PhoneNotConnectedError, get_pairing_token, get_phone_channel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/devices", tags=["devices"])


@router.websocket("/phone/ws")
async def phone_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    channel = get_phone_channel()
    registered = False
    try:
        raw = await websocket.receive_json()
        if raw.get("type") != "register":
            await websocket.close(code=4400)
            return
        registration = PhoneRegistration.model_validate(raw)
        ack = await channel.handle_registration(websocket, registration)
        await websocket.send_text(ack.model_dump_json(by_alias=True))
        if not ack.accepted:
            await websocket.close(code=4401)
            return
        registered = True

        while True:
            raw = await websocket.receive_json()
            frame_type = raw.get("type")
            if frame_type == "event":
                envelope = PhoneEventEnvelope.model_validate(raw)
                event_ack = await channel.handle_event(envelope)
                await websocket.send_text(event_ack.model_dump_json(by_alias=True))
            elif frame_type == "event_batch":
                batch = PhoneEventBatch.model_validate(raw)
                for envelope in batch.events:
                    event_ack = await channel.handle_event(envelope)
                    await websocket.send_text(event_ack.model_dump_json(by_alias=True))
            elif frame_type == "heartbeat":
                await channel.handle_heartbeat(HeartbeatFrame.model_validate(raw))
            elif frame_type == "command_ack":
                await channel.handle_command_ack(CommandAckIn.model_validate(raw))
            else:
                logger.warning("Unknown frame type from phone websocket: %r", frame_type)
    except WebSocketDisconnect:
        pass
    except ValidationError:
        logger.exception("Invalid frame from phone websocket; closing connection")
        with contextlib.suppress(Exception):
            await websocket.close(code=4400)
    except Exception:
        logger.exception("Unhandled error in phone websocket handler; closing connection")
        with contextlib.suppress(Exception):
            await websocket.close(code=1011)
    finally:
        if registered:
            await channel.disconnect(websocket)


@router.get("/phone/state", response_model=PhoneDeviceState)
def phone_state() -> PhoneDeviceState:
    return get_phone_channel().state()


@router.post("/phone/commands", status_code=202)
async def dispatch_phone_command(request: CommandDispatchRequest) -> dict:
    try:
        command = await get_phone_channel().dispatch_command(request)
    except PhoneNotConnectedError as exc:
        raise HTTPException(409, "No phone is currently connected.") from exc
    return {
        "command_id": command.command_id,
        "command_type": command.command_type.value,
        "dispatched_at": command.timestamp,
    }


@router.post("/phone/disconnect")
async def force_disconnect_phone() -> dict:
    """Dashboard dev control ("Simulate disconnection"): closes the phone's
    live WebSocket from the server side so its reconnect-with-backoff logic
    can be exercised without touching the physical device."""
    if not await get_phone_channel().force_disconnect():
        raise HTTPException(409, "No phone is currently connected.")
    return {"disconnected": True}


@router.get("/phone/commands/{command_id}", response_model=PhoneCommandStatus)
def phone_command_status(command_id: str) -> PhoneCommandStatus:
    status = get_phone_channel().command_status(command_id)
    if status is None:
        raise HTTPException(404, f"Command '{command_id}' not found.")
    return status


@router.get("/pairing-token")
def phone_pairing_token() -> dict:
    settings = get_settings()
    if settings.environment != "development":
        raise HTTPException(403, "Pairing token is only exposed when SEVENTH_SENSE_ENVIRONMENT=development.")
    return {"pairing_token": get_pairing_token()}


@router.get("/bluetooth/status")
def bluetooth_status() -> dict:
    """Returns whether the Bluetooth RFCOMM bridge is enabled and running.

    The phone's Connection screen (and setup scripts) can poll this to
    confirm the laptop is ready to accept a Bluetooth connection.
    """
    from app.services.bluetooth_bridge import get_bluetooth_bridge

    bridge = get_bluetooth_bridge()
    return {
        "enabled": bridge is not None,
        "running": bridge is not None,
        "transport": "bluetooth_rfcomm",
        "note": (
            "Pair the phone with this laptop via OS Bluetooth settings, "
            "then select this laptop from the Connection screen in the app."
            if bridge is not None
            else "Set SEVENTH_SENSE_BLUETOOTH_ENABLED=true and restart the backend to enable."
        ),
    }
