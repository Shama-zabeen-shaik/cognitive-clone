"""Watch device channel API: WS /api/v1/devices/watch/ws for
registration/feature-events/commands/acks, plus REST endpoints the
dashboard's dev controls use to drive it.

Mirrors api/devices.py (phone channel) but uses the watch protocol.
"""

from __future__ import annotations

import contextlib
import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.schemas.watch_protocol import (
    WatchCommandAck,
    WatchCommandDispatchRequest,
    WatchDeviceState,
    WatchFeatureBatch,
    WatchFeatureEvent,
    WatchHeartbeat,
    WatchRegistration,
)
from app.services.watch_channel import (
    WatchNotConnectedError,
    get_watch_channel,
    get_watch_pairing_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/devices/watch", tags=["watch"])


@router.websocket("/ws")
async def watch_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    channel = get_watch_channel()
    registered = False
    try:
        raw = await websocket.receive_json()
        if raw.get("type") != "watch_register":
            await websocket.close(code=4400)
            return
        registration = WatchRegistration.model_validate(raw)
        ack = await channel.handle_registration(websocket, registration)
        await websocket.send_text(ack.model_dump_json(by_alias=True))
        if not ack.accepted:
            await websocket.close(code=4401)
            return
        registered = True

        while True:
            raw = await websocket.receive_json()
            frame_type = raw.get("type")
            if frame_type == "watch_feature":
                event = WatchFeatureEvent.model_validate(raw)
                ack_dict = await channel.handle_feature_event(event)
                await websocket.send_text(
                    '{"type":"watch_feature_ack","eventId":"' + ack_dict["event_id"] + '","status":"' + ack_dict["status"] + '"}'
                )
            elif frame_type == "watch_feature_batch":
                batch = WatchFeatureBatch.model_validate(raw)
                for event in batch.events:
                    ack_dict = await channel.handle_feature_event(event)
                    await websocket.send_text(
                        '{"type":"watch_feature_ack","eventId":"' + ack_dict["event_id"] + '","status":"' + ack_dict["status"] + '"}'
                    )
            elif frame_type == "watch_heartbeat":
                await channel.handle_heartbeat(WatchHeartbeat.model_validate(raw))
            elif frame_type == "watch_command_ack":
                await channel.handle_command_ack(WatchCommandAck.model_validate(raw))
            else:
                logger.warning("Unknown frame type from watch websocket: %r", frame_type)
    except WebSocketDisconnect:
        pass
    except ValidationError:
        logger.exception("Invalid frame from watch websocket; closing connection")
        with contextlib.suppress(Exception):
            await websocket.close(code=4400)
    except Exception:
        logger.exception("Unhandled error in watch websocket handler; closing connection")
        with contextlib.suppress(Exception):
            await websocket.close(code=1011)
    finally:
        if registered:
            await channel.disconnect(websocket)


@router.get("/state", response_model=WatchDeviceState)
def watch_state() -> WatchDeviceState:
    return get_watch_channel().state()


@router.post("/commands", status_code=202)
async def dispatch_watch_command(request: WatchCommandDispatchRequest) -> dict:
    try:
        command = await get_watch_channel().dispatch_command(request)
    except WatchNotConnectedError as exc:
        raise HTTPException(409, "No watch is currently connected.") from exc
    return {
        "command_id": command.command_id,
        "intervention_type": command.intervention_type.value,
        "issued_at": command.issued_at.isoformat(),
    }


@router.post("/disconnect")
async def force_disconnect_watch() -> dict:
    """Dashboard dev control: closes the watch's live WebSocket from the
    server side so its reconnect-with-backoff logic can be exercised."""
    if not await get_watch_channel().force_disconnect():
        raise HTTPException(409, "No watch is currently connected.")
    return {"disconnected": True}


@router.get("/commands/{command_id}")
def watch_command_status(command_id: str) -> dict:
    status = get_watch_channel().command_status(command_id)
    if status is None:
        raise HTTPException(404, f"Command '{command_id}' not found.")
    return status


@router.get("/pairing-token")
def watch_pairing_token() -> dict:
    """Returns the well-known mock pairing token (dev/demo only).
    In production this would be gated behind environment=development."""
    return {"pairing_token": get_watch_pairing_token()}
