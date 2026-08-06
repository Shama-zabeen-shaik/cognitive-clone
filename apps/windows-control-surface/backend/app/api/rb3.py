"""RB3 Gen 2 Vision Kit device channel API: WS /api/v1/devices/rb3/ws for
registration/feature-events/commands/acks, plus REST endpoints the
dashboard's dev controls use to drive it.

Mirrors api/watch.py (watch channel) but uses the RB3 protocol.
"""

from __future__ import annotations

import contextlib
import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.schemas.rb3_protocol import (
    RB3_MOCK_PAIRING_TOKEN,
    Rb3CommandAck,
    Rb3CommandDispatchRequest,
    Rb3DeviceState,
    Rb3FeatureBatch,
    Rb3FeatureEvent,
    Rb3Heartbeat,
    Rb3Registration,
)
from app.services.rb3_channel import Rb3NotConnectedError, get_rb3_channel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/devices/rb3", tags=["rb3"])


@router.websocket("/ws")
async def rb3_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    channel = get_rb3_channel()
    registered = False
    try:
        raw = await websocket.receive_json()
        if raw.get("type") != "rb3_register":
            await websocket.close(code=4400)
            return
        registration = Rb3Registration.model_validate(raw)
        ack = await channel.handle_registration(websocket, registration)
        await websocket.send_text(ack.model_dump_json(by_alias=True))
        if not ack.accepted:
            await websocket.close(code=4401)
            return
        registered = True

        while True:
            raw = await websocket.receive_json()
            frame_type = raw.get("type")
            if frame_type == "rb3_feature":
                event = Rb3FeatureEvent.model_validate(raw)
                ack_dict = await channel.handle_feature_event(event)
                await websocket.send_text(
                    '{"type":"rb3_feature_ack","eventId":"' + ack_dict["event_id"] + '","status":"' + ack_dict["status"] + '"}'
                )
            elif frame_type == "rb3_feature_batch":
                batch = Rb3FeatureBatch.model_validate(raw)
                for event in batch.events:
                    ack_dict = await channel.handle_feature_event(event)
                    await websocket.send_text(
                        '{"type":"rb3_feature_ack","eventId":"' + ack_dict["event_id"] + '","status":"' + ack_dict["status"] + '"}'
                    )
            elif frame_type == "rb3_heartbeat":
                await channel.handle_heartbeat(Rb3Heartbeat.model_validate(raw))
            elif frame_type == "rb3_command_ack":
                await channel.handle_command_ack(Rb3CommandAck.model_validate(raw))
            else:
                logger.warning("Unknown frame type from rb3 websocket: %r", frame_type)
    except WebSocketDisconnect:
        pass
    except ValidationError:
        logger.exception("Invalid frame from rb3 websocket; closing connection")
        with contextlib.suppress(Exception):
            await websocket.close(code=4400)
    except Exception:
        logger.exception("Unhandled error in rb3 websocket handler; closing connection")
        with contextlib.suppress(Exception):
            await websocket.close(code=1011)
    finally:
        if registered:
            await channel.disconnect(websocket)


@router.get("/state", response_model=Rb3DeviceState)
def rb3_state() -> Rb3DeviceState:
    return get_rb3_channel().state()


@router.post("/commands", status_code=202)
async def dispatch_rb3_command(request: Rb3CommandDispatchRequest) -> dict:
    try:
        command = await get_rb3_channel().dispatch_command(request)
    except Rb3NotConnectedError as exc:
        raise HTTPException(409, "No RB3 device is currently connected.") from exc
    return {
        "command_id": command.command_id,
        "control_type": command.control_type.value,
        "issued_at": command.issued_at.isoformat(),
    }


@router.post("/disconnect")
async def force_disconnect_rb3() -> dict:
    """Dashboard dev control: closes the RB3 device's live WebSocket from
    the server side so its reconnect-with-backoff logic can be exercised."""
    if not await get_rb3_channel().force_disconnect():
        raise HTTPException(409, "No RB3 device is currently connected.")
    return {"disconnected": True}


@router.get("/commands/{command_id}")
def rb3_command_status(command_id: str) -> dict:
    status = get_rb3_channel().command_status(command_id)
    if status is None:
        raise HTTPException(404, f"Command '{command_id}' not found.")
    return status


@router.get("/pairing-token")
def rb3_pairing_token() -> dict:
    """Returns the well-known mock pairing token (dev/demo only).
    In production this would be gated behind environment=development."""
    return {"pairing_token": RB3_MOCK_PAIRING_TOKEN}
