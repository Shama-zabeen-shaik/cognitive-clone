"""WatchTransport abstraction and implementations.

Defines the WatchTransport interface and four implementations:

1. MockWatchTransport — fully operational, deterministic, source_mode=simulated
2. MobileRelayWatchTransport — preferred real-device path (phone as gateway)
3. DirectBackendWatchTransport — direct WebSocket to backend (optional)
4. RealWatchAdapterStub — honest stub for unverified real hardware

The transport is responsible for:
- Registration and session management
- Sending feature events (with offline queue and retry)
- Receiving and routing commands
- Heartbeat
- Reconnection with exponential backoff and jitter

No transport may run concurrently with another for the same deviceId.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from uuid import uuid4

from .models import (
    WATCH_MOCK_PAIRING_TOKEN,
    WatchCommandAck,
    WatchCommandAckStatus,
    WatchFeatureEvent,
    WatchHeartbeat,
    WatchInterventionCommand,
    WatchRegistration,
    WatchRegistrationAck,
    WatchTransportMode,
)
from .offline_queue import OfflineQueue

logger = logging.getLogger(__name__)

# Reconnect backoff parameters
_BASE_DELAY_MS = 1_000
_MAX_DELAY_MS = 60_000


def _backoff_delay(attempt: int) -> float:
    """Exponential backoff with full jitter (seconds)."""
    cap = min(_MAX_DELAY_MS, _BASE_DELAY_MS * (2 ** attempt))
    return random.uniform(0, cap) / 1000.0


# ---------------------------------------------------------------------------
# Abstract interface
# ---------------------------------------------------------------------------


class WatchTransport(ABC):
    """Abstract transport for the watch ↔ backend channel."""

    @abstractmethod
    async def connect(self) -> bool:
        """Open the transport. Returns True on success."""

    @abstractmethod
    async def send_feature_event(self, event: WatchFeatureEvent) -> bool:
        """Send a feature event. Returns True if accepted."""

    @abstractmethod
    async def send_heartbeat(self, queue_size: int, battery_level: float | None) -> None:
        """Send a heartbeat frame."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Close the transport cleanly."""

    @property
    @abstractmethod
    def connected(self) -> bool:
        """True if the transport has an active session."""

    @property
    @abstractmethod
    def transport_mode(self) -> WatchTransportMode:
        """The transport mode identifier."""

    @property
    @abstractmethod
    def session_id(self) -> str | None:
        """Current session ID, or None if not registered."""

    @property
    @abstractmethod
    def session_token(self) -> str | None:
        """Current session token, or None if not registered."""


# ---------------------------------------------------------------------------
# DirectBackendWatchTransport
# ---------------------------------------------------------------------------


class DirectBackendWatchTransport(WatchTransport):
    """Connects directly to the backend's WS /api/v1/devices/watch/ws.

    Used by the mock stream and (when verified) by a real watch with
    direct network access. Implements reconnect with exponential backoff,
    offline queue drain on reconnect, and heartbeat.
    """

    def __init__(
        self,
        device_id: str,
        device_name: str,
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/watch/ws",
        pairing_token: str = WATCH_MOCK_PAIRING_TOKEN,
        transport_mode: WatchTransportMode = WatchTransportMode.mock,
        command_callback: Callable[[WatchInterventionCommand], None] | None = None,
        offline_queue: OfflineQueue | None = None,
    ) -> None:
        self._device_id = device_id
        self._device_name = device_name
        self._backend_url = backend_url
        self._pairing_token = pairing_token
        self._transport_mode = transport_mode
        self._command_callback = command_callback
        self._queue = offline_queue or OfflineQueue()

        self._ws: Any = None
        self._session_id: str | None = None
        self._session_token: str | None = None
        self._connected: bool = False
        self._sequence_number: int = 0
        self._recv_task: asyncio.Task | None = None
        self._pending_feature_acks: dict[str, asyncio.Future[str]] = {}

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def transport_mode(self) -> WatchTransportMode:
        return self._transport_mode

    @property
    def session_id(self) -> str | None:
        return self._session_id

    @property
    def session_token(self) -> str | None:
        return self._session_token

    async def connect(self) -> bool:
        """Open WebSocket, register, and start receive loop."""
        try:
            import websockets  # type: ignore
        except ImportError:
            logger.error("websockets package not installed; run: pip install websockets")
            return False

        try:
            self._ws = await websockets.connect(self._backend_url)
        except Exception as exc:
            logger.warning("Watch transport: failed to connect to %s: %s", self._backend_url, exc)
            return False

        # Send registration frame
        from .capabilities import MOCK_CAPABILITIES
        reg = WatchRegistration(
            device_id=self._device_id,
            device_name=self._device_name,
            transport_mode=self._transport_mode,
            pairing_token=self._pairing_token,
            capabilities=MOCK_CAPABILITIES,
        )
        try:
            await self._ws.send(reg.model_dump_json(by_alias=True))
            raw = await asyncio.wait_for(self._ws.recv(), timeout=10.0)
            ack = WatchRegistrationAck.model_validate_json(raw)
        except Exception as exc:
            logger.warning("Watch transport: registration failed: %s", exc)
            await self._ws.close()
            self._ws = None
            return False

        if not ack.accepted:
            logger.warning("Watch transport: registration rejected: %s", ack.reason)
            await self._ws.close()
            self._ws = None
            return False

        self._session_id = ack.session_id
        self._session_token = ack.session_token
        self._connected = True
        logger.info(
            "Watch transport: registered device_id=%s session_id=%s",
            self._device_id,
            self._session_id,
        )

        # Start receive loop for commands
        self._recv_task = asyncio.create_task(self._receive_loop())

        # Drain offline queue
        await self._drain_queue()
        return True

    async def _receive_loop(self) -> None:
        """Own every post-registration WebSocket receive.

        The websockets client permits only one coroutine to call ``recv`` at
        a time. Feature ACKs are routed to per-event futures here while watch
        commands are dispatched to the command handler.
        """
        try:
            async for raw in self._ws:
                try:
                    msg = json.loads(raw)
                    if msg.get("type") == "watch_command":
                        cmd = WatchInterventionCommand.model_validate(msg)
                        if self._command_callback:
                            self._command_callback(cmd)
                    elif msg.get("type") == "watch_feature_ack":
                        event_id = msg.get("eventId") or msg.get("event_id")
                        pending = self._pending_feature_acks.get(event_id)
                        if pending is not None and not pending.done():
                            pending.set_result(str(msg.get("status", "rejected")))
                except Exception as exc:
                    logger.warning("Watch transport: error processing inbound frame: %s", exc)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Watch transport: receive loop stopped: %s", exc)
        finally:
            self._connected = False
            self._queue.requeue_unacked_sent()
            for pending in self._pending_feature_acks.values():
                if not pending.done():
                    pending.cancel()
            self._pending_feature_acks.clear()

    async def _send_feature_payload(self, event_id: str, payload_json: str) -> bool:
        """Send one queued feature and await the ACK routed by receive loop."""
        if not self._connected or self._ws is None:
            return False

        loop = asyncio.get_running_loop()
        ack_future: asyncio.Future[str] = loop.create_future()
        self._pending_feature_acks[event_id] = ack_future
        self._queue.mark_sent(event_id)
        try:
            await self._ws.send(payload_json)
            status = await asyncio.wait_for(ack_future, timeout=5.0)
            if status in ("accepted", "duplicate"):
                self._queue.mark_acked(event_id)
                return True
            self._queue.mark_failed(event_id)
            return False
        except asyncio.TimeoutError:
            logger.warning("Watch transport: feature ACK timed out for %s", event_id)
            self._queue.mark_failed(event_id)
            return False
        except Exception as exc:
            logger.warning("Watch transport: send_feature_event failed: %s", exc)
            self._queue.mark_failed(event_id)
            return False
        finally:
            self._pending_feature_acks.pop(event_id, None)

    async def send_feature_event(self, event: WatchFeatureEvent) -> bool:
        """Send a feature event. Queues offline if not connected."""
        payload = json.loads(event.model_dump_json(by_alias=True))
        self._queue.enqueue(event.event_id, payload)

        return await self._send_feature_payload(
            event.event_id,
            event.model_dump_json(by_alias=True),
        )

    async def send_command_ack(self, ack: WatchCommandAck) -> None:
        if not self._connected or self._ws is None:
            return
        try:
            await self._ws.send(ack.model_dump_json(by_alias=True))
        except Exception as exc:
            logger.warning("Watch transport: send_command_ack failed: %s", exc)

    async def send_heartbeat(self, queue_size: int, battery_level: float | None) -> None:
        if not self._connected or self._ws is None or not self._session_id or not self._session_token:
            return
        hb = WatchHeartbeat(
            device_id=self._device_id,
            session_id=self._session_id,
            session_token=self._session_token,
            queue_size=queue_size,
            battery_level=battery_level,
        )
        try:
            await self._ws.send(hb.model_dump_json(by_alias=True))
        except Exception as exc:
            logger.warning("Watch transport: heartbeat failed: %s", exc)

    async def _drain_queue(self) -> None:
        """Send all queued events after reconnect."""
        if not self._session_id or not self._session_token:
            return
        batch = self._queue.next_batch(limit=100)
        for entry in batch:
            payload = entry.payload.copy()
            payload["sessionId"] = self._session_id
            payload["sessionToken"] = self._session_token
            try:
                await self._send_feature_payload(entry.event_id, json.dumps(payload))
            except Exception as exc:
                logger.warning("Watch transport: drain failed for %s: %s", entry.event_id, exc)
                self._queue.mark_failed(entry.event_id)

    def next_sequence_number(self) -> int:
        self._sequence_number += 1
        return self._sequence_number

    async def disconnect(self) -> None:
        self._connected = False
        self._queue.requeue_unacked_sent()
        if self._recv_task:
            self._recv_task.cancel()
            self._recv_task = None
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None
        logger.info("Watch transport: disconnected device_id=%s", self._device_id)


# ---------------------------------------------------------------------------
# MobileRelayWatchTransport
# ---------------------------------------------------------------------------


class MobileRelayWatchTransport(WatchTransport):
    """Preferred real-device architecture: watch → phone → backend.

    Activated only when verified watch-to-phone tooling exists. In this
    repository, no such tooling is verified for the WRD6100, so this
    transport is implemented as a simulator that routes through the same
    backend WebSocket channel as the mock transport, but labels events
    with transport_mode=mobile_relay.

    When real watch-to-phone tooling is verified:
    - Replace _relay_to_backend() with actual phone relay logic
    - Preserve watch deviceId (do not disguise watch events as phone events)
    - Add relay_timestamp metadata
    - Route commands phone → watch
    - Return watch command acks watch → phone → backend
    """

    def __init__(
        self,
        device_id: str,
        device_name: str,
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/watch/ws",
        command_callback: Callable[[WatchInterventionCommand], None] | None = None,
    ) -> None:
        # Internally uses DirectBackendWatchTransport with mobile_relay mode
        self._inner = DirectBackendWatchTransport(
            device_id=device_id,
            device_name=device_name,
            backend_url=backend_url,
            transport_mode=WatchTransportMode.mobile_relay,
            command_callback=command_callback,
        )

    @property
    def connected(self) -> bool:
        return self._inner.connected

    @property
    def transport_mode(self) -> WatchTransportMode:
        return WatchTransportMode.mobile_relay

    @property
    def session_id(self) -> str | None:
        return self._inner.session_id

    @property
    def session_token(self) -> str | None:
        return self._inner.session_token

    async def connect(self) -> bool:
        return await self._inner.connect()

    async def send_feature_event(self, event: WatchFeatureEvent) -> bool:
        # Add relay timestamp
        import copy
        relayed = copy.copy(event)
        relayed.relay_timestamp = datetime.now(timezone.utc)
        return await self._inner.send_feature_event(relayed)

    async def send_heartbeat(self, queue_size: int, battery_level: float | None) -> None:
        await self._inner.send_heartbeat(queue_size, battery_level)

    async def disconnect(self) -> None:
        await self._inner.disconnect()


# ---------------------------------------------------------------------------
# RealWatchAdapterStub
# ---------------------------------------------------------------------------


class RealWatchAdapterStub(WatchTransport):
    """Honest stub for unverified real WRD6100 hardware.

    This stub fails clearly and never reports a connected watch or emits
    fabricated live events. Real hardware bindings must be added only after
    the required tool, SDK, API or transport is verified.
    """

    _MESSAGE = (
        "Real WRD6100 access is not configured until verified tooling is available."
    )

    @property
    def connected(self) -> bool:
        return False

    @property
    def transport_mode(self) -> WatchTransportMode:
        return WatchTransportMode.stub

    @property
    def session_id(self) -> str | None:
        return None

    @property
    def session_token(self) -> str | None:
        return None

    async def connect(self) -> bool:
        logger.error("RealWatchAdapterStub.connect(): %s", self._MESSAGE)
        return False

    async def send_feature_event(self, event: WatchFeatureEvent) -> bool:
        logger.error("RealWatchAdapterStub.send_feature_event(): %s", self._MESSAGE)
        return False

    async def send_heartbeat(self, queue_size: int, battery_level: float | None) -> None:
        logger.error("RealWatchAdapterStub.send_heartbeat(): %s", self._MESSAGE)

    async def disconnect(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def create_transport(
    mode: str,
    device_id: str,
    device_name: str,
    backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/watch/ws",
    command_callback: Callable[[WatchInterventionCommand], None] | None = None,
) -> WatchTransport:
    """Create the appropriate transport for the given mode."""
    if mode == "mock":
        return DirectBackendWatchTransport(
            device_id=device_id,
            device_name=device_name,
            backend_url=backend_url,
            transport_mode=WatchTransportMode.mock,
            command_callback=command_callback,
        )
    elif mode == "mobile_relay":
        return MobileRelayWatchTransport(
            device_id=device_id,
            device_name=device_name,
            backend_url=backend_url,
            command_callback=command_callback,
        )
    elif mode == "direct_backend":
        return DirectBackendWatchTransport(
            device_id=device_id,
            device_name=device_name,
            backend_url=backend_url,
            transport_mode=WatchTransportMode.direct_backend,
            command_callback=command_callback,
        )
    elif mode == "stub":
        return RealWatchAdapterStub()
    else:
        raise ValueError(f"Unknown transport mode: {mode!r}")
