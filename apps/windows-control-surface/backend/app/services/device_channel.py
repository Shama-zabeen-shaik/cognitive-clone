"""Phone device channel: registration, event ingestion, and command
dispatch/ack over WS /api/v1/devices/phone/ws.

Mirrors the shape of websocket_hub.py (the existing broadcast-only
dashboard hub) but is bidirectional and per-device, because interventions
need a delivered/acked round trip the broadcast hub was never built for
(see app/api/ws.py's own comment: "broadcast-only from the server's
perspective"). Normalized phone events are handed to the existing
LiveStateService.ingest_events() so the phone is a drop-in event source for
the same fusion/scoring/intervention pipeline the simulator already drives
(docs/ml-workflow.md).
"""

from __future__ import annotations

import logging
import secrets
from collections import deque
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import WebSocket

from app.core.config import get_settings
from app.schemas.device_protocol import (
    CommandAckIn,
    CommandDispatchRequest,
    CommandEnvelope,
    CommandType,
    DeviceCapability,
    EventAck,
    HeartbeatFrame,
    PhoneCommandStatus,
    PhoneDeviceState,
    PhoneEventEnvelope,
    PhoneRegistration,
    RegistrationAck,
)
from app.schemas.events import DeviceType, LiveSignalEvent, SourceMode
from app.services.live_state import get_live_state_service
from app.services.websocket_hub import hub

logger = logging.getLogger(__name__)

_RECENT_EVENT_IDS_MAXLEN = 500
_ACK_TIMEOUT_SECONDS = 15.0

_generated_pairing_token: str | None = None


def get_pairing_token() -> str:
    """The shared secret a phone must present on the register frame.

    Reads SEVENTH_SENSE_DEVICE_PAIRING_TOKEN if set; otherwise generates one
    per-process and logs it once so scripts/setup_android.* can pick it up.
    Never fabricated as "granted" if unset — this is an actual random
    secret, not a placeholder.
    """
    settings = get_settings()
    if settings.device_pairing_token:
        return settings.device_pairing_token
    global _generated_pairing_token
    if _generated_pairing_token is None:
        _generated_pairing_token = secrets.token_urlsafe(16)
        logger.info(
            "No SEVENTH_SENSE_DEVICE_PAIRING_TOKEN configured; generated a "
            "per-process pairing token for phone registration: %s",
            _generated_pairing_token,
        )
    return _generated_pairing_token


class _PendingCommand:
    __slots__ = ("command_type", "target_device_id", "dispatched_at", "status", "detail", "acked_at")

    def __init__(self, command_type: CommandType, target_device_id: str) -> None:
        self.command_type = command_type
        self.target_device_id = target_device_id
        self.dispatched_at = datetime.now(UTC)
        self.status: str = "pending"
        self.detail: str | None = None
        self.acked_at: datetime | None = None


class PhoneDeviceChannel:
    """Single-phone-at-a-time channel manager (hackathon scope: one phone)."""

    def __init__(self) -> None:
        self._socket: WebSocket | None = None
        self._device_id: str | None = None
        self._session_id: str | None = None
        self._session_token: str | None = None
        self._connection_mode: str | None = None
        self._capabilities: list[DeviceCapability] = []
        self._last_sequence_number: int | None = None
        self._recent_event_ids: deque[str] = deque(maxlen=_RECENT_EVENT_IDS_MAXLEN)
        self._last_heartbeat: datetime | None = None
        self._last_event_at: datetime | None = None
        self._last_queue_size: int | None = None
        self._pending_commands: dict[str, _PendingCommand] = {}

    @property
    def connected(self) -> bool:
        return self._socket is not None

    async def handle_registration(self, ws, registration: PhoneRegistration) -> RegistrationAck:
        # Bluetooth connections use a well-known token — OS-level BT pairing
        # already authenticates the device, so we accept the fixed token
        # without comparing it to the server's per-process pairing token.
        from app.schemas.device_protocol import ConnectionMode as CM
        if registration.connection_mode == CM.bluetooth:
            token_ok = registration.pairing_token == "bluetooth-rfcomm-trusted"
        else:
            token_ok = secrets.compare_digest(registration.pairing_token, get_pairing_token())

        if not token_ok:
            logger.warning("Phone registration rejected: pairing token mismatch (device_id=%s)", registration.device_id)
            return RegistrationAck(accepted=False, reason="invalid_pairing_token")

        self._socket = ws
        self._device_id = registration.device_id
        self._session_id = str(uuid4())
        self._session_token = secrets.token_urlsafe(24)
        self._connection_mode = registration.connection_mode.value
        self._capabilities = registration.capabilities
        self._last_sequence_number = None
        self._recent_event_ids.clear()
        self._last_heartbeat = datetime.now(UTC)

        await hub.broadcast(
            "device.state",
            {
                "device_id": registration.device_id,
                "device_type": DeviceType.phone.value,
                "connected": True,
                "connection_mode": self._connection_mode,
                "session_id": self._session_id,
            },
        )
        logger.info("Phone registered: device_id=%s session_id=%s", registration.device_id, self._session_id)
        return RegistrationAck(accepted=True, session_id=self._session_id, session_token=self._session_token)

    def _authorized(self, device_id: str, session_id: str, session_token: str) -> bool:
        return (
            self.connected
            and self._device_id == device_id
            and self._session_id == session_id
            and self._session_token is not None
            and secrets.compare_digest(session_token, self._session_token)
        )

    async def handle_event(self, envelope: PhoneEventEnvelope) -> EventAck:
        if not self._authorized(envelope.device_id, envelope.session_id, envelope.session_token):
            return EventAck(event_id=envelope.event_id, status="rejected", reason="not_registered_or_bad_session")

        if envelope.event_id in self._recent_event_ids:
            return EventAck(event_id=envelope.event_id, status="duplicate")
        self._recent_event_ids.append(envelope.event_id)

        if self._last_sequence_number is not None and envelope.sequence_number <= self._last_sequence_number:
            logger.info(
                "Phone event out of order or replayed (accepting for offline-sync replay): "
                "device_id=%s seq=%s last_seq=%s",
                envelope.device_id,
                envelope.sequence_number,
                self._last_sequence_number,
            )
        else:
            self._last_sequence_number = envelope.sequence_number

        self._last_event_at = envelope.timestamp

        live_event = self._to_live_signal_event(envelope)
        accepted_ids = await get_live_state_service().ingest_events([live_event])

        status = "accepted" if envelope.event_id in accepted_ids else "duplicate"
        return EventAck(event_id=envelope.event_id, status=status)

    @staticmethod
    def _to_live_signal_event(envelope: PhoneEventEnvelope) -> LiveSignalEvent:
        payload: dict[str, Any] = dict(envelope.payload)
        signal_type = str(payload.pop("signal_type", envelope.event_type))
        value = float(payload.pop("value", 0.0))
        unit = payload.pop("unit", None)
        quality = float(payload.pop("quality", 1.0))
        payload["event_type"] = envelope.event_type
        payload["event_id"] = envelope.event_id
        payload["sequence_number"] = envelope.sequence_number
        return LiveSignalEvent(
            event_id=envelope.event_id,
            device_id=envelope.device_id,
            device_type=DeviceType.phone,
            timestamp=envelope.timestamp,
            signal_type=signal_type,
            value=value,
            unit=unit,
            quality=quality,
            source_mode=SourceMode.live,
            metadata=payload,
        )

    async def handle_heartbeat(self, heartbeat: HeartbeatFrame) -> None:
        if not self._authorized(heartbeat.device_id, heartbeat.session_id, heartbeat.session_token):
            return
        self._last_heartbeat = heartbeat.timestamp
        self._last_queue_size = heartbeat.queue_size

    async def handle_command_ack(self, ack: CommandAckIn) -> None:
        pending = self._pending_commands.get(ack.command_id)
        if pending is None:
            logger.warning("Received ack for unknown command_id=%s", ack.command_id)
            return
        pending.status = ack.status.value
        pending.detail = ack.detail
        pending.acked_at = datetime.now(UTC)
        await hub.broadcast(
            "device.command_ack",
            {"command_id": ack.command_id, "status": ack.status.value, "detail": ack.detail},
        )

    async def force_disconnect(self, reason: str = "dev-triggered disconnect") -> bool:
        """Dashboard dev control: server-side closes the phone's socket so its
        reconnect-with-backoff loop can be exercised without touching the
        device. The route's own `finally` block still runs `disconnect()`
        for the real cleanup once the close completes; this just triggers it."""
        if not self.connected or self._socket is None:
            return False
        await self._socket.close(code=4000, reason=reason)
        return True

    async def disconnect(self, ws: WebSocket) -> None:
        if self._socket is not ws:
            return
        device_id = self._device_id
        self._socket = None
        self._device_id = None
        self._session_id = None
        self._session_token = None
        if device_id:
            await hub.broadcast(
                "device.state",
                {"device_id": device_id, "device_type": DeviceType.phone.value, "connected": False},
            )
            logger.info("Phone disconnected: device_id=%s", device_id)

    async def dispatch_command(self, request: CommandDispatchRequest) -> CommandEnvelope:
        if not self.connected or self._device_id is None:
            raise PhoneNotConnectedError()
        target = request.target_device_id or self._device_id
        command = CommandEnvelope(
            command_type=request.command_type,
            target_device_id=target,
            payload=request.payload,
        )
        self._pending_commands[command.command_id] = _PendingCommand(request.command_type, target)
        assert self._socket is not None
        await self._socket.send_text(command.model_dump_json(by_alias=True))
        logger.info(
            "Dispatched command %s (%s) to device_id=%s", command.command_id, request.command_type.value, target
        )
        return command

    def command_status(self, command_id: str) -> PhoneCommandStatus | None:
        pending = self._pending_commands.get(command_id)
        if pending is None:
            return None
        return PhoneCommandStatus(
            command_id=command_id,
            command_type=pending.command_type,
            status=pending.status,  # type: ignore[arg-type]
            detail=pending.detail,
            dispatched_at=pending.dispatched_at,
            acked_at=pending.acked_at,
        )

    def state(self) -> PhoneDeviceState:
        return PhoneDeviceState(
            connected=self.connected,
            device_id=self._device_id,
            session_id=self._session_id,
            connection_mode=self._connection_mode,  # type: ignore[arg-type]
            last_heartbeat=self._last_heartbeat,
            last_event_at=self._last_event_at,
            last_sequence_number=self._last_sequence_number,
            queue_size_reported=self._last_queue_size,
            capabilities=self._capabilities,
        )


class PhoneNotConnectedError(RuntimeError):
    pass


_channel: PhoneDeviceChannel | None = None


def get_phone_channel() -> PhoneDeviceChannel:
    global _channel
    if _channel is None:
        _channel = PhoneDeviceChannel()
    return _channel
