"""WRD6100 watch device channel: registration, feature-event ingestion,
command dispatch/ack, and heartbeats over WS /api/v1/devices/watch/ws.

Mirrors PhoneDeviceChannel (services/device_channel.py) but adapted for the
watch protocol:
- Accepts WatchRegistration (type="watch_register")
- Ingests WatchFeatureEvent / WatchFeatureBatch → LiveStateService
- Dispatches WatchInterventionCommand → watch
- Receives WatchCommandAck → dashboard broadcast
- Accepts WatchHeartbeat

The watch is a contributor to the central state estimate, not the sole
decision maker. No diagnosis, no medical claims.
"""

from __future__ import annotations

import logging
import secrets
from collections import deque
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.schemas.events import DeviceType, LiveSignalEvent, SourceMode
from app.schemas.watch_protocol import (
    BreathingPattern,
    WatchCapability,
    WatchCommandAck,
    WatchCommandAckStatus,
    WatchCommandDispatchRequest,
    WatchDeviceState,
    WatchFeatureBatch,
    WatchFeatureEvent,
    WatchHeartbeat,
    WatchInterventionCommand,
    WatchInterventionType,
    WatchRegistration,
    WatchRegistrationAck,
    WatchTransportMode,
    WATCH_MOCK_PAIRING_TOKEN,
)
from app.services.live_state import get_live_state_service
from app.services.websocket_hub import hub

logger = logging.getLogger(__name__)

_RECENT_EVENT_IDS_MAXLEN = 500
_DEFAULT_COMMAND_EXPIRY_SECONDS = 120


def _registration_priority(registration: WatchRegistration) -> int:
    """Prefer the commercial wearable over legacy POC and mock clients.

    The current protocol exposes one primary watch to orchestration. A lower
    priority reconnect must not silently steal that channel from the user's
    Galaxy Watch while a support moment is in progress.
    """
    device_id = registration.device_id.lower()
    if registration.transport_mode in (WatchTransportMode.mock, WatchTransportMode.stub):
        return 0
    if device_id.startswith("watch-"):
        return 30
    if device_id.startswith("wrd6100-"):
        return 10
    return 20


def _get_watch_pairing_token() -> str:
    """Accept the well-known mock/relay token. For real hardware, this would
    be a per-process secret like the phone's pairing token."""
    return WATCH_MOCK_PAIRING_TOKEN


class _PendingWatchCommand:
    __slots__ = ("intervention_type", "target_device_id", "dispatched_at", "status", "detail", "acked_at", "user_feedback")

    def __init__(self, intervention_type: WatchInterventionType, target_device_id: str) -> None:
        self.intervention_type = intervention_type
        self.target_device_id = target_device_id
        self.dispatched_at = datetime.now(UTC)
        self.status: str = "pending"
        self.detail: str | None = None
        self.acked_at: datetime | None = None
        self.user_feedback: str | None = None


class WatchDeviceChannel:
    """Single-watch-at-a-time channel manager (hackathon scope: one watch)."""

    def __init__(self) -> None:
        self._socket: Any = None
        self._device_id: str | None = None
        self._session_id: str | None = None
        self._session_token: str | None = None
        self._transport_mode: WatchTransportMode | None = None
        self._capabilities: list[WatchCapability] = []
        self._last_sequence_number: int | None = None
        self._recent_event_ids: deque[str] = deque(maxlen=_RECENT_EVENT_IDS_MAXLEN)
        self._last_heartbeat: datetime | None = None
        self._last_feature_at: datetime | None = None
        self._last_queue_size: int | None = None
        self._last_battery_level: float | None = None
        self._last_baseline_maturity: float | None = None
        self._source_mode: str = "simulated"
        self._pending_commands: dict[str, _PendingWatchCommand] = {}

    @property
    def connected(self) -> bool:
        return self._socket is not None

    async def handle_registration(self, ws: Any, registration: WatchRegistration) -> WatchRegistrationAck:
        # Accept the well-known mock/relay token; real hardware would use a
        # per-process secret (same pattern as phone channel).
        token_ok = registration.pairing_token == _get_watch_pairing_token()
        if not token_ok:
            logger.warning(
                "Watch registration rejected: pairing token mismatch (device_id=%s)",
                registration.device_id,
            )
            return WatchRegistrationAck(accepted=False, reason="invalid_pairing_token")

        if self.connected and self._device_id is not None and self._socket is not ws:
            current_priority = 30 if self._device_id.lower().startswith("watch-") else (
                10 if self._device_id.lower().startswith("wrd6100-") else 20
            )
            incoming_priority = _registration_priority(registration)
            if incoming_priority < current_priority:
                logger.info(
                    "Watch registration held as fallback: device_id=%s active_device_id=%s",
                    registration.device_id,
                    self._device_id,
                )
                return WatchRegistrationAck(
                    accepted=False,
                    reason="higher_priority_watch_active",
                )
            await self._socket.close(code=4001, reason="primary watch replaced")

        self._socket = ws
        self._device_id = registration.device_id
        self._session_id = str(uuid4())
        self._session_token = secrets.token_urlsafe(24)
        self._transport_mode = registration.transport_mode
        self._capabilities = registration.capabilities
        self._last_sequence_number = None
        self._recent_event_ids.clear()
        self._last_heartbeat = datetime.now(UTC)
        self._source_mode = (
            "simulated"
            if registration.transport_mode in (WatchTransportMode.mock, WatchTransportMode.stub)
            else "live"
        )

        await hub.broadcast(
            "device.state",
            {
                "device_id": registration.device_id,
                "device_type": DeviceType.watch.value,
                "connected": True,
                "transport_mode": registration.transport_mode.value,
                "session_id": self._session_id,
                "source_mode": self._source_mode,
                "capabilities": [c.model_dump() for c in registration.capabilities],
            },
        )
        logger.info(
            "Watch registered: device_id=%s session_id=%s transport=%s",
            registration.device_id,
            self._session_id,
            registration.transport_mode.value,
        )
        return WatchRegistrationAck(
            accepted=True,
            session_id=self._session_id,
            session_token=self._session_token,
        )

    def _authorized(self, device_id: str, session_id: str, session_token: str) -> bool:
        return (
            self.connected
            and self._device_id == device_id
            and self._session_id == session_id
            and self._session_token is not None
            and secrets.compare_digest(session_token, self._session_token)
        )

    async def handle_feature_event(self, event: WatchFeatureEvent) -> dict:
        """Ingest a single watch feature event → LiveStateService."""
        if not self._authorized(event.device_id, event.session_id, event.session_token):
            return {"event_id": event.event_id, "status": "rejected", "reason": "not_registered_or_bad_session"}

        if event.event_id in self._recent_event_ids:
            return {"event_id": event.event_id, "status": "duplicate"}
        self._recent_event_ids.append(event.event_id)

        # Sequence-gap diagnostics (accept out-of-order for offline replay)
        if self._last_sequence_number is not None and event.sequence_number <= self._last_sequence_number:
            logger.info(
                "Watch event out-of-order or replayed (accepting for offline replay): "
                "device_id=%s seq=%s last_seq=%s",
                event.device_id,
                event.sequence_number,
                self._last_sequence_number,
            )
        else:
            self._last_sequence_number = event.sequence_number

        self._last_feature_at = event.sample_timestamp
        if event.battery_level is not None:
            self._last_battery_level = event.battery_level
        if event.baseline_maturity is not None:
            self._last_baseline_maturity = event.baseline_maturity

        live_events = self._to_live_signal_events(event)
        await get_live_state_service().ingest_events(live_events)

        return {"event_id": event.event_id, "status": "accepted"}

    @staticmethod
    def _to_live_signal_events(event: WatchFeatureEvent) -> list[LiveSignalEvent]:
        """Map a WatchFeatureEvent to one or more LiveSignalEvents for the
        central scoring pipeline. Uses the canonical signal names from
        configs/feature_schema.v1.yaml (watch group)."""
        source = SourceMode.simulated if event.transport_mode == WatchTransportMode.mock else SourceMode.live
        ts = event.sample_timestamp
        did = event.device_id
        meta_base = {
            "event_id": event.event_id,
            "sequence_number": event.sequence_number,
            "transport_mode": event.transport_mode.value,
            "baseline_maturity": event.baseline_maturity,
            "confidence_score": event.confidence_score,
            "sample_coverage": event.sample_coverage,
        }

        events: list[LiveSignalEvent] = []

        # Motion / activity
        events.append(LiveSignalEvent(
            device_id=did, device_type=DeviceType.watch, timestamp=ts,
            signal_type="movement_level", value=event.activity_level,
            quality=event.activity_confidence, source_mode=source,
            metadata={**meta_base, "motion_variability": event.motion_variability,
                      "stillness_duration_minutes": event.stillness_duration_minutes},
        ))

        # HR (only when quality > 0 and not "unavailable")
        if event.hr_signal_quality > 0.0 and event.hr_trend != "unavailable":
            hr_value = event.hr_relative_to_baseline if event.hr_relative_to_baseline is not None else 0.0
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.watch, timestamp=ts,
                signal_type="heart_rate_delta_from_baseline", value=hr_value,
                unit="bpm", quality=event.hr_signal_quality, source_mode=source,
                metadata={**meta_base, "hr_trend": event.hr_trend},
            ))

        # Skin temperature (only when quality > 0 and not "unavailable")
        if event.skin_temp_signal_quality > 0.0 and event.skin_temp_trend != "unavailable":
            temp_value = event.skin_temp_relative_to_baseline if event.skin_temp_relative_to_baseline is not None else 0.0
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.watch, timestamp=ts,
                signal_type="skin_temp_relative_to_baseline", value=temp_value,
                quality=event.skin_temp_signal_quality, source_mode=source,
                metadata={**meta_base, "skin_temp_trend": event.skin_temp_trend},
            ))

        return events

    async def handle_heartbeat(self, heartbeat: WatchHeartbeat) -> None:
        if not self._authorized(heartbeat.device_id, heartbeat.session_id, heartbeat.session_token):
            return
        self._last_heartbeat = heartbeat.timestamp
        self._last_queue_size = heartbeat.queue_size
        if heartbeat.battery_level is not None:
            self._last_battery_level = heartbeat.battery_level

    async def handle_command_ack(self, ack: WatchCommandAck) -> None:
        pending = self._pending_commands.get(ack.command_id)
        if pending is None:
            logger.warning("Watch: received ack for unknown command_id=%s", ack.command_id)
            return
        pending.status = ack.status.value
        pending.detail = ack.detail
        pending.acked_at = datetime.now(UTC)
        pending.user_feedback = ack.user_feedback
        await hub.broadcast(
            "device.command_ack",
            {
                "command_id": ack.command_id,
                "device_id": ack.device_id,
                "device_type": "watch",
                "status": ack.status.value,
                "detail": ack.detail,
                "user_feedback": ack.user_feedback,
            },
        )
        logger.info(
            "Watch command ack: command_id=%s status=%s feedback=%s",
            ack.command_id,
            ack.status.value,
            ack.user_feedback,
        )

    async def dispatch_command(self, request: WatchCommandDispatchRequest) -> WatchInterventionCommand:
        if not self.connected or self._device_id is None:
            raise WatchNotConnectedError()
        target = request.target_device_id or self._device_id

        # Default breathing pattern for GUIDED_BREATHING if not provided
        breathing = request.breathing_pattern
        if request.intervention_type == WatchInterventionType.guided_breathing and breathing is None:
            breathing = BreathingPattern(
                inhale_seconds=4.0, hold_seconds=0.0, exhale_seconds=6.0,
                rest_seconds=1.0, cycles=4, allow_breath_hold=False,
            )

        command = WatchInterventionCommand(
            target_device_id=target,
            intervention_type=request.intervention_type,
            duration_seconds=request.duration_seconds,
            intensity=request.intensity,
            breathing_pattern=breathing,
            reason_code=request.reason_code,
            allow_snooze=request.allow_snooze,
            allow_cancel=request.allow_cancel,
            source_mode=self._source_mode,
        )
        self._pending_commands[command.command_id] = _PendingWatchCommand(
            request.intervention_type, target
        )
        assert self._socket is not None
        await self._socket.send_text(command.model_dump_json(by_alias=True))
        logger.info(
            "Dispatched watch command %s (%s) to device_id=%s",
            command.command_id,
            request.intervention_type.value,
            target,
        )
        return command

    async def force_disconnect(self, reason: str = "dev-triggered disconnect") -> bool:
        if not self.connected or self._socket is None:
            return False
        await self._socket.close(code=4000, reason=reason)
        return True

    async def disconnect(self, ws: Any) -> None:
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
                {"device_id": device_id, "device_type": DeviceType.watch.value, "connected": False},
            )
            logger.info("Watch disconnected: device_id=%s", device_id)

    def command_status(self, command_id: str) -> dict | None:
        pending = self._pending_commands.get(command_id)
        if pending is None:
            return None
        return {
            "command_id": command_id,
            "intervention_type": pending.intervention_type.value,
            "status": pending.status,
            "detail": pending.detail,
            "dispatched_at": pending.dispatched_at.isoformat(),
            "acked_at": pending.acked_at.isoformat() if pending.acked_at else None,
            "user_feedback": pending.user_feedback,
        }

    def state(self) -> WatchDeviceState:
        return WatchDeviceState(
            connected=self.connected,
            device_id=self._device_id,
            session_id=self._session_id,
            transport_mode=self._transport_mode,
            capabilities=self._capabilities,
            last_heartbeat=self._last_heartbeat,
            last_feature_at=self._last_feature_at,
            last_sequence_number=self._last_sequence_number,
            queue_size_reported=self._last_queue_size,
            battery_level=self._last_battery_level,
            baseline_maturity=self._last_baseline_maturity,
            source_mode=self._source_mode,
        )


class WatchNotConnectedError(RuntimeError):
    pass


_channel: WatchDeviceChannel | None = None


def get_watch_channel() -> WatchDeviceChannel:
    global _channel
    if _channel is None:
        _channel = WatchDeviceChannel()
    return _channel
