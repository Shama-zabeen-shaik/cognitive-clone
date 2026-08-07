"""RB3 Gen 2 Vision Kit device channel: registration, feature-event
ingestion, control-command dispatch/ack, and heartbeats over
WS /api/v1/devices/rb3/ws.

Mirrors WatchDeviceChannel (services/watch_channel.py) but adapted for the
RB3 protocol:
- Accepts Rb3Registration (type="rb3_register")
- Ingests Rb3FeatureEvent / Rb3FeatureBatch -> LiveStateService
- Dispatches Rb3ControlCommand -> RB3 device (software-only: pause/resume
  capture, recalibrate baseline — there is no physical actuator to command)
- Receives Rb3CommandAck -> dashboard broadcast
- Accepts Rb3Heartbeat

The RB3 device is a contributor to the central state estimate, not the sole
decision maker. No diagnosis, no medical claims, no face recognition, no
raw video, no biometric identification. See docs/privacy-and-limitations.md.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections import deque
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.schemas.events import DeviceType, LiveSignalEvent, SourceMode
from app.schemas.rb3_protocol import (
    RB3_MOCK_PAIRING_TOKEN,
    Rb3Capability,
    Rb3CommandAck,
    Rb3CommandAckStatus,
    Rb3CommandDispatchRequest,
    Rb3ControlCommand,
    Rb3ControlType,
    Rb3DeviceState,
    Rb3FeatureBatch,
    Rb3FeatureEvent,
    Rb3Heartbeat,
    Rb3Registration,
    Rb3RegistrationAck,
    Rb3TransportMode,
)
from app.services.live_state import get_live_state_service
from app.services.websocket_hub import hub

logger = logging.getLogger(__name__)

_RECENT_EVENT_IDS_MAXLEN = 500


def _get_rb3_pairing_token() -> str:
    """Accept the well-known mock token. For real hardware, this would be a
    per-process secret like the phone/watch pairing tokens."""
    return RB3_MOCK_PAIRING_TOKEN


class _PendingRb3Command:
    __slots__ = ("control_type", "target_device_id", "dispatched_at", "status", "detail", "acked_at")

    def __init__(self, control_type: Rb3ControlType, target_device_id: str) -> None:
        self.control_type = control_type
        self.target_device_id = target_device_id
        self.dispatched_at = datetime.now(UTC)
        self.status: str = "pending"
        self.detail: str | None = None
        self.acked_at: datetime | None = None


class Rb3DeviceChannel:
    """Single-RB3-at-a-time channel manager (hackathon scope: one device)."""

    def __init__(self) -> None:
        self._socket: Any = None
        self._device_id: str | None = None
        self._session_id: str | None = None
        self._session_token: str | None = None
        self._transport_mode: Rb3TransportMode | None = None
        self._capabilities: list[Rb3Capability] = []
        self._last_sequence_number: int | None = None
        self._recent_event_ids: deque[str] = deque(maxlen=_RECENT_EVENT_IDS_MAXLEN)
        self._last_heartbeat: datetime | None = None
        self._last_feature_at: datetime | None = None
        self._last_queue_size: int | None = None
        self._capture_paused: bool = False
        self._last_baseline_maturity: float | None = None
        self._source_mode: str = "simulated"
        self._pending_commands: dict[str, _PendingRb3Command] = {}

    @property
    def connected(self) -> bool:
        return self._socket is not None

    async def handle_registration(self, ws: Any, registration: Rb3Registration) -> Rb3RegistrationAck:
        token_ok = registration.pairing_token == _get_rb3_pairing_token()
        if not token_ok:
            logger.warning(
                "RB3 registration rejected: pairing token mismatch (device_id=%s)",
                registration.device_id,
            )
            return Rb3RegistrationAck(accepted=False, reason="invalid_pairing_token")

        self._socket = ws
        self._device_id = registration.device_id
        self._session_id = str(uuid4())
        self._session_token = secrets.token_urlsafe(24)
        self._transport_mode = registration.transport_mode
        self._capabilities = registration.capabilities
        self._last_sequence_number = None
        self._recent_event_ids.clear()
        self._last_heartbeat = datetime.now(UTC)
        self._capture_paused = False
        self._source_mode = (
            "simulated"
            if registration.transport_mode in (Rb3TransportMode.mock, Rb3TransportMode.stub)
            else "live"
        )

        try:
            await asyncio.wait_for(
                hub.broadcast(
                    "device.state",
                    {
                        "device_id": registration.device_id,
                        "device_type": DeviceType.rb3_vision.value,
                        "connected": True,
                        "transport_mode": registration.transport_mode.value,
                        "session_id": self._session_id,
                        "source_mode": self._source_mode,
                        "capabilities": [c.model_dump() for c in registration.capabilities],
                    },
                ),
                timeout=1.0,
            )
        except TimeoutError:
            logger.warning("RB3 device-state broadcast timed out; registration continues")
        logger.info(
            "RB3 registered: device_id=%s session_id=%s transport=%s",
            registration.device_id,
            self._session_id,
            registration.transport_mode.value,
        )
        return Rb3RegistrationAck(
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

    async def handle_feature_event(self, event: Rb3FeatureEvent) -> dict:
        """Ingest a single RB3 feature event -> LiveStateService."""
        if not self._authorized(event.device_id, event.session_id, event.session_token):
            return {"event_id": event.event_id, "status": "rejected", "reason": "not_registered_or_bad_session"}

        if event.event_id in self._recent_event_ids:
            return {"event_id": event.event_id, "status": "duplicate"}
        self._recent_event_ids.append(event.event_id)

        # Sequence-gap diagnostics (accept out-of-order for offline replay)
        if self._last_sequence_number is not None and event.sequence_number <= self._last_sequence_number:
            logger.info(
                "RB3 event out-of-order or replayed (accepting for offline replay): "
                "device_id=%s seq=%s last_seq=%s",
                event.device_id,
                event.sequence_number,
                self._last_sequence_number,
            )
        else:
            self._last_sequence_number = event.sequence_number

        self._last_feature_at = event.sample_timestamp
        self._capture_paused = event.capture_paused
        if event.baseline_maturity is not None:
            self._last_baseline_maturity = event.baseline_maturity

        live_events = self._to_live_signal_events(event)
        await get_live_state_service().ingest_events(live_events)

        return {"event_id": event.event_id, "status": "accepted"}

    @staticmethod
    def _to_live_signal_events(event: Rb3FeatureEvent) -> list[LiveSignalEvent]:
        """Map an Rb3FeatureEvent to LiveSignalEvents for the central scoring
        pipeline. Uses the canonical signal names from
        configs/feature_schema.v1.yaml (vision group), plus the raw
        environmental signals from shared/schemas/rb3_context_frame.schema.json."""
        source = SourceMode.simulated if event.transport_mode == Rb3TransportMode.mock else SourceMode.live
        ts = event.sample_timestamp
        did = event.device_id
        meta_base = {
            "event_id": event.event_id,
            "sequence_number": event.sequence_number,
            "transport_mode": event.transport_mode.value,
            "baseline_maturity": event.baseline_maturity,
            "confidence_score": event.confidence_score,
            "sample_coverage": event.sample_coverage,
            "frame_captured": event.frame_captured,
            "frame_discarded": event.frame_discarded,
        }

        events: list[LiveSignalEvent] = []

        # Physical RB3 camera output is an uncalibrated brightness index, not
        # lux. Mock events retain ambient_lux until a physical calibration is
        # available, but a live event must never publish a placeholder 0 lux.
        if event.ambient_brightness is None:
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="ambient_lux", value=event.ambient_lux,
                unit="lux", quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ))
        if event.ambient_brightness is not None:
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="ambient_brightness", value=event.ambient_brightness,
                unit="index", quality=event.confidence_score, source_mode=source,
                metadata={**meta_base, "calibrated_lux": False},
            ))
        events.append(LiveSignalEvent(
            device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
            signal_type="motion_load", value=event.motion_load,
            quality=event.confidence_score, source_mode=source,
            metadata=meta_base,
        ))
        events.extend([
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="person_count", value=float(event.person_count), unit="people",
                quality=event.person_count_confidence, source_mode=source,
                metadata={**meta_base, "identity_inference": False},
            ),
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="other_people_count", value=float(event.other_people_count), unit="people",
                quality=event.person_count_confidence, source_mode=source,
                metadata={**meta_base, "derivation": "max(0, person_count - 1)"},
            ),
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="ambient_light_state", value=float(event.ambient_light_state),
                unit="state", quality=event.confidence_score, source_mode=source,
                metadata={**meta_base, "states": {"-1": "dark", "0": "normal", "1": "bright"}},
            ),
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="sudden_movement_detected", value=float(event.sudden_movement_detected),
                unit="boolean", quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ),
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="posture_state", value=float(event.posture_state), unit="state",
                quality=event.confidence_score, source_mode=source,
                metadata={**meta_base, "states": {"0": "away", "1": "neutral", "2": "deviation"}},
            ),
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="same_state_duration_seconds", value=event.same_state_duration_seconds,
                unit="seconds", quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ),
            LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="prolonged_state_detected", value=float(event.prolonged_state_detected),
                unit="boolean", quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ),
        ])
        if event.sound_available and event.sound_level_dbfs is not None:
            events.extend([
                LiveSignalEvent(
                    device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                    signal_type="sound_level_dbfs", value=event.sound_level_dbfs, unit="dBFS",
                    quality=event.confidence_score, source_mode=source,
                    metadata={**meta_base, "calibrated_spl": False, "raw_audio_retained": False},
                ),
                LiveSignalEvent(
                    device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                    signal_type="sound_state", value=float(event.sound_state), unit="state",
                    quality=event.confidence_score, source_mode=source,
                    metadata={**meta_base, "states": {"-1": "quiet", "0": "normal", "1": "loud"}},
                ),
            ])

        # Presence/posture-derived features — only emitted with useful
        # confidence to avoid feeding the fusion pipeline all-zero noise
        # when nothing has been derived yet.
        if event.confidence_score > 0.0:
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="person_present_ratio", value=event.person_present_ratio,
                quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ))
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="slouch_score_mean", value=event.slouch_score_mean,
                quality=event.confidence_score, source_mode=source,
                metadata={**meta_base, "baseline_maturity": event.baseline_maturity},
            ))
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="head_forward_score_mean", value=event.head_forward_score_mean,
                quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ))
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="posture_variability", value=event.posture_variability,
                quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ))
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="restlessness_score", value=event.restlessness_score,
                quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ))
            events.append(LiveSignalEvent(
                device_id=did, device_type=DeviceType.rb3_vision, timestamp=ts,
                signal_type="away_from_desk_ratio", value=event.away_from_desk_ratio,
                quality=event.confidence_score, source_mode=source,
                metadata=meta_base,
            ))

        return events

    async def handle_heartbeat(self, heartbeat: Rb3Heartbeat) -> None:
        if not self._authorized(heartbeat.device_id, heartbeat.session_id, heartbeat.session_token):
            return
        self._last_heartbeat = heartbeat.timestamp
        self._last_queue_size = heartbeat.queue_size
        self._capture_paused = heartbeat.capture_paused

    async def handle_command_ack(self, ack: Rb3CommandAck) -> None:
        pending = self._pending_commands.get(ack.command_id)
        if pending is None:
            logger.warning("RB3: received ack for unknown command_id=%s", ack.command_id)
            return
        pending.status = ack.status.value
        pending.detail = ack.detail
        pending.acked_at = datetime.now(UTC)
        await hub.broadcast(
            "device.command_ack",
            {
                "command_id": ack.command_id,
                "device_id": ack.device_id,
                "device_type": "rb3_vision",
                "status": ack.status.value,
                "detail": ack.detail,
            },
        )
        logger.info(
            "RB3 command ack: command_id=%s status=%s",
            ack.command_id,
            ack.status.value,
        )

    async def dispatch_command(self, request: Rb3CommandDispatchRequest) -> Rb3ControlCommand:
        if not self.connected or self._device_id is None:
            raise Rb3NotConnectedError()
        target = request.target_device_id or self._device_id

        command = Rb3ControlCommand(
            target_device_id=target,
            control_type=request.control_type,
            reason_code=request.reason_code,
            source_mode=self._source_mode,
        )
        self._pending_commands[command.command_id] = _PendingRb3Command(
            request.control_type, target
        )
        assert self._socket is not None
        await self._socket.send_text(command.model_dump_json(by_alias=True))
        logger.info(
            "Dispatched RB3 command %s (%s) to device_id=%s",
            command.command_id,
            request.control_type.value,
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
                {"device_id": device_id, "device_type": DeviceType.rb3_vision.value, "connected": False},
            )
            logger.info("RB3 disconnected: device_id=%s", device_id)

    def command_status(self, command_id: str) -> dict | None:
        pending = self._pending_commands.get(command_id)
        if pending is None:
            return None
        return {
            "command_id": command_id,
            "control_type": pending.control_type.value,
            "status": pending.status,
            "detail": pending.detail,
            "dispatched_at": pending.dispatched_at.isoformat(),
            "acked_at": pending.acked_at.isoformat() if pending.acked_at else None,
        }

    def state(self) -> Rb3DeviceState:
        return Rb3DeviceState(
            connected=self.connected,
            device_id=self._device_id,
            session_id=self._session_id,
            transport_mode=self._transport_mode,
            capabilities=self._capabilities,
            last_heartbeat=self._last_heartbeat,
            last_feature_at=self._last_feature_at,
            last_sequence_number=self._last_sequence_number,
            queue_size_reported=self._last_queue_size,
            capture_paused=self._capture_paused,
            baseline_maturity=self._last_baseline_maturity,
            source_mode=self._source_mode,
        )


class Rb3NotConnectedError(RuntimeError):
    pass


_channel: Rb3DeviceChannel | None = None


def get_rb3_channel() -> Rb3DeviceChannel:
    global _channel
    if _channel is None:
        _channel = Rb3DeviceChannel()
    return _channel
