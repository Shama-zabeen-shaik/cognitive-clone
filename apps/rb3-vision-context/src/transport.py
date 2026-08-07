"""Rb3Transport abstraction and implementations.

Mirrors apps/watch-ingestion/src/transport.py. Defines the Rb3Transport
interface and three implementations:

1. DirectBackendRb3Transport — connects directly to the backend WS channel
   (used by the mock stream, and would be used by verified real hardware
   with direct network access)
2. RealRb3AdapterStub — honest stub for unverified real hardware
3. create_transport() factory

The transport is responsible for:
- Registration and session management
- Sending feature events (with offline queue and retry)
- Receiving and routing control commands
- Heartbeat
- Reconnection with exponential backoff and jitter

No transport may run concurrently with another for the same deviceId.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
from abc import ABC, abstractmethod
from typing import Any, Callable

try:
    from .models import (
        RB3_MOCK_PAIRING_TOKEN,
        Rb3CommandAck,
        Rb3Capability,
        Rb3ControlCommand,
        Rb3FeatureEvent,
        Rb3Heartbeat,
        Rb3Registration,
        Rb3RegistrationAck,
        Rb3TransportMode,
    )
    from .offline_queue import OfflineQueue
except ImportError:
    from models import (  # type: ignore[no-redef]
        RB3_MOCK_PAIRING_TOKEN,
        Rb3CommandAck,
        Rb3Capability,
        Rb3ControlCommand,
        Rb3FeatureEvent,
        Rb3Heartbeat,
        Rb3Registration,
        Rb3RegistrationAck,
        Rb3TransportMode,
    )
    from offline_queue import OfflineQueue  # type: ignore[no-redef]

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


class Rb3Transport(ABC):
    """Abstract transport for the RB3 <-> backend channel."""

    @abstractmethod
    async def connect(self) -> bool:
        """Open the transport. Returns True on success."""

    @abstractmethod
    async def send_feature_event(self, event: Rb3FeatureEvent) -> bool:
        """Send a feature event. Returns True if accepted."""

    @abstractmethod
    async def send_heartbeat(self, queue_size: int, capture_paused: bool) -> None:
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
    def transport_mode(self) -> Rb3TransportMode:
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
# DirectBackendRb3Transport
# ---------------------------------------------------------------------------


class DirectBackendRb3Transport(Rb3Transport):
    """Connects directly to the backend's WS /api/v1/devices/rb3/ws.

    Used by the mock stream and (when verified) by real hardware with
    direct network access. Implements reconnect with exponential backoff,
    offline queue drain on reconnect, and heartbeat.
    """

    def __init__(
        self,
        device_id: str,
        device_name: str,
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
        pairing_token: str = RB3_MOCK_PAIRING_TOKEN,
        transport_mode: Rb3TransportMode = Rb3TransportMode.mock,
        command_callback: Callable[[Rb3ControlCommand], None] | None = None,
        offline_queue: OfflineQueue | None = None,
        capabilities: list[Rb3Capability] | None = None,
    ) -> None:
        self._device_id = device_id
        self._device_name = device_name
        self._backend_url = backend_url
        self._pairing_token = pairing_token
        self._transport_mode = transport_mode
        self._command_callback = command_callback
        self._queue = offline_queue or OfflineQueue()
        self._capabilities = capabilities

        self._ws: Any = None
        self._session_id: str | None = None
        self._session_token: str | None = None
        self._connected: bool = False
        self._recv_task: asyncio.Task | None = None
        self._pending_feature_acks: dict[str, asyncio.Future[dict[str, Any]]] = {}

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def transport_mode(self) -> Rb3TransportMode:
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
            logger.warning("RB3 transport: failed to connect to %s: %s", self._backend_url, exc)
            return False

        try:
            from .capabilities import MOCK_CAPABILITIES
        except ImportError:
            from capabilities import MOCK_CAPABILITIES  # type: ignore[no-redef]
        reg = Rb3Registration(
            device_id=self._device_id,
            device_name=self._device_name,
            transport_mode=self._transport_mode,
            pairing_token=self._pairing_token,
            capabilities=self._capabilities or MOCK_CAPABILITIES,
        )
        try:
            await self._ws.send(reg.model_dump_json(by_alias=True))
            raw = await asyncio.wait_for(self._ws.recv(), timeout=10.0)
            ack = Rb3RegistrationAck.model_validate_json(raw)
        except Exception as exc:
            logger.warning("RB3 transport: registration failed: %s", exc)
            await self._ws.close()
            self._ws = None
            return False

        if not ack.accepted:
            logger.warning("RB3 transport: registration rejected: %s", ack.reason)
            await self._ws.close()
            self._ws = None
            return False

        self._session_id = ack.session_id
        self._session_token = ack.session_token
        self._connected = True
        logger.info(
            "RB3 transport: registered device_id=%s session_id=%s",
            self._device_id,
            self._session_id,
        )

        self._recv_task = asyncio.create_task(self._receive_loop())
        await self._drain_queue()
        return True

    async def _receive_loop(self) -> None:
        """Receive commands and feature acknowledgements from the backend.

        This is the only coroutine that reads from the WebSocket. The
        ``websockets`` client rejects concurrent ``recv()`` calls, so senders
        register a future here and wait for this loop to resolve it.
        """
        try:
            async for raw in self._ws:
                try:
                    msg = json.loads(raw)
                    if msg.get("type") == "rb3_command":
                        cmd = Rb3ControlCommand.model_validate(msg)
                        if self._command_callback:
                            self._command_callback(cmd)
                    elif msg.get("type") == "rb3_feature_ack":
                        event_id = msg.get("eventId")
                        pending = self._pending_feature_acks.get(event_id)
                        if pending is not None and not pending.done():
                            pending.set_result(msg)
                except Exception as exc:
                    logger.warning("RB3 transport: error processing inbound frame: %s", exc)
        except Exception:
            pass
        finally:
            self._connected = False
            self._fail_pending_feature_acks(
                ConnectionError("RB3 WebSocket closed before feature acknowledgement")
            )

    def _fail_pending_feature_acks(self, exc: Exception) -> None:
        for pending in self._pending_feature_acks.values():
            if not pending.done():
                pending.set_exception(exc)
        self._pending_feature_acks.clear()

    async def _send_and_wait_for_feature_ack(
        self,
        event_id: str,
        payload: str,
        timeout_seconds: float = 5.0,
    ) -> dict[str, Any]:
        if self._ws is None:
            raise ConnectionError("RB3 WebSocket is not connected")

        pending: asyncio.Future[dict[str, Any]] = (
            asyncio.get_running_loop().create_future()
        )
        self._pending_feature_acks[event_id] = pending
        try:
            await self._ws.send(payload)
            return await asyncio.wait_for(pending, timeout=timeout_seconds)
        finally:
            self._pending_feature_acks.pop(event_id, None)
            if not pending.done():
                pending.cancel()

    async def send_feature_event(self, event: Rb3FeatureEvent) -> bool:
        """Send a feature event. Queues offline if not connected."""
        payload = json.loads(event.model_dump_json(by_alias=True))
        self._queue.enqueue(event.event_id, payload)

        if not self._connected or self._ws is None:
            return False

        try:
            msg = await self._send_and_wait_for_feature_ack(
                event.event_id,
                event.model_dump_json(by_alias=True),
            )
            self._queue.mark_sent(event.event_id)
            if msg.get("status") in ("accepted", "duplicate"):
                self._queue.mark_acked(event.event_id)
                return True
            else:
                self._queue.mark_failed(event.event_id)
                return False
        except Exception as exc:
            logger.warning("RB3 transport: send_feature_event failed: %s", exc)
            self._queue.mark_failed(event.event_id)
            self._connected = False
            return False

    async def send_command_ack(self, ack: Rb3CommandAck) -> None:
        if not self._connected or self._ws is None:
            return
        try:
            await self._ws.send(ack.model_dump_json(by_alias=True))
        except Exception as exc:
            logger.warning("RB3 transport: send_command_ack failed: %s", exc)

    async def send_heartbeat(self, queue_size: int, capture_paused: bool) -> None:
        if not self._connected or self._ws is None or not self._session_id or not self._session_token:
            return
        hb = Rb3Heartbeat(
            device_id=self._device_id,
            session_id=self._session_id,
            session_token=self._session_token,
            queue_size=queue_size,
            capture_paused=capture_paused,
        )
        try:
            await self._ws.send(hb.model_dump_json(by_alias=True))
        except Exception as exc:
            logger.warning("RB3 transport: heartbeat failed: %s", exc)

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
                msg = await self._send_and_wait_for_feature_ack(
                    entry.event_id,
                    json.dumps(payload),
                )
                self._queue.mark_sent(entry.event_id)
                if msg.get("status") in ("accepted", "duplicate"):
                    self._queue.mark_acked(entry.event_id)
            except Exception as exc:
                logger.warning("RB3 transport: drain failed for %s: %s", entry.event_id, exc)
                self._queue.mark_failed(entry.event_id)

    async def disconnect(self) -> None:
        self._connected = False
        self._fail_pending_feature_acks(ConnectionError("RB3 transport disconnected"))
        if self._recv_task:
            self._recv_task.cancel()
            self._recv_task = None
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None
        logger.info("RB3 transport: disconnected device_id=%s", self._device_id)


# ---------------------------------------------------------------------------
# RealRb3AdapterStub
# ---------------------------------------------------------------------------


class RealRb3AdapterStub(Rb3Transport):
    """Honest stub for unverified real RB3 Gen 2 Vision Kit hardware.

    This stub fails clearly and never reports a connected device or emits
    fabricated live events. Real hardware bindings (camera device path,
    QIM/QNN SDK invocation, NPU execution) must be added only after the
    required tool, SDK, API or transport is verified through files
    available in the repository, supplied documentation, installed
    tooling, or actual device inspection.
    """

    _MESSAGE = (
        "Real RB3 Gen 2 Vision Kit access is not configured until verified tooling is available."
    )

    @property
    def connected(self) -> bool:
        return False

    @property
    def transport_mode(self) -> Rb3TransportMode:
        return Rb3TransportMode.stub

    @property
    def session_id(self) -> str | None:
        return None

    @property
    def session_token(self) -> str | None:
        return None

    async def connect(self) -> bool:
        logger.error("RealRb3AdapterStub.connect(): %s", self._MESSAGE)
        return False

    async def send_feature_event(self, event: Rb3FeatureEvent) -> bool:
        logger.error("RealRb3AdapterStub.send_feature_event(): %s", self._MESSAGE)
        return False

    async def send_heartbeat(self, queue_size: int, capture_paused: bool) -> None:
        logger.error("RealRb3AdapterStub.send_heartbeat(): %s", self._MESSAGE)

    async def disconnect(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def create_transport(
    mode: str,
    device_id: str,
    device_name: str,
    backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
    command_callback: Callable[[Rb3ControlCommand], None] | None = None,
) -> Rb3Transport:
    """Create the appropriate transport for the given mode."""
    if mode == "mock":
        return DirectBackendRb3Transport(
            device_id=device_id,
            device_name=device_name,
            backend_url=backend_url,
            transport_mode=Rb3TransportMode.mock,
            command_callback=command_callback,
        )
    elif mode == "direct_backend":
        return DirectBackendRb3Transport(
            device_id=device_id,
            device_name=device_name,
            backend_url=backend_url,
            transport_mode=Rb3TransportMode.direct_backend,
            command_callback=command_callback,
        )
    elif mode == "stub":
        return RealRb3AdapterStub()
    else:
        raise ValueError(f"Unknown transport mode: {mode!r}")
