"""Bluetooth Classic RFCOMM bridge for the phone device channel.

Accepts a Bluetooth RFCOMM connection from the Android phone and bridges it
to the existing PhoneDeviceChannel protocol pipeline — the same pipeline the
WebSocket route (api/devices.py) drives. This means the phone can connect
wirelessly over Bluetooth without a USB cable, using the identical JSON frame
protocol (register → registration_ack → event/heartbeat/command_ack ↔
event_ack/command).

Wire format: newline-delimited JSON (one frame per line), matching the
BluetoothDeviceClient on the Android side.

**Dependency**: PyBluez2 (`pip install pybluez2`). On Windows this requires
the built-in Bluetooth stack (no third-party driver needed). On Linux,
`bluez` must be installed and the user must be in the `bluetooth` group.

**Usage**: Call `start_bluetooth_bridge(loop)` once at application startup
(e.g. from a FastAPI `lifespan` handler). The bridge runs in a daemon thread
and accepts one phone connection at a time (matching the WebSocket channel's
single-phone-at-a-time scope).

Set `SEVENTH_SENSE_BLUETOOTH_ENABLED=true` in `.env` to activate; the bridge
is disabled by default so the app starts cleanly on machines without
Bluetooth hardware.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from typing import TYPE_CHECKING, Any

logger = logging.getLogger(__name__)

# SPP UUID — must match BluetoothDeviceClient.SPP_UUID on the Android side.
_SPP_UUID = "00001101-0000-1000-8000-00805F9B34FB"
_SERVICE_NAME = "SeventhSensePhone"

# Module-level singleton.
_bridge: BluetoothBridge | None = None


# ---------------------------------------------------------------------------
# Fake-WebSocket adapter
# ---------------------------------------------------------------------------

class _BluetoothSocketAdapter:
    """Wraps a pybluez BluetoothSocket to expose the subset of the FastAPI
    WebSocket interface that PhoneDeviceChannel uses:
    - ``send_text(text)``  (async)
    - ``close(code, reason)``  (async)

    Identity comparison (``ws is adapter``) works normally because each
    accepted connection gets its own adapter instance.
    """

    def __init__(self, bt_socket: Any, loop: asyncio.AbstractEventLoop) -> None:
        self._socket = bt_socket
        self._loop = loop
        self._closed = False

    async def send_text(self, text: str) -> None:
        if self._closed:
            return
        data = (text + "\n").encode("utf-8")
        try:
            await self._loop.run_in_executor(None, self._socket.send, data)
        except Exception as exc:
            logger.debug("BT send_text failed: %s", exc)

    async def close(self, code: int = 1000, reason: str = "") -> None:
        self._closed = True
        try:
            self._socket.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Bridge
# ---------------------------------------------------------------------------

class BluetoothBridge:
    """Accepts one RFCOMM connection at a time and bridges it to
    PhoneDeviceChannel using the same frame-dispatch logic as the WebSocket
    route in api/devices.py."""

    def __init__(self) -> None:
        self._server_socket: Any = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._loop: asyncio.AbstractEventLoop | None = None

    # ---- lifecycle ----------------------------------------------------------

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Start the RFCOMM server in a daemon thread. Safe to call once."""
        self._loop = loop
        self._running = True
        self._thread = threading.Thread(target=self._serve, name="bt-bridge", daemon=True)
        self._thread.start()
        logger.info("Bluetooth RFCOMM bridge starting (UUID=%s)", _SPP_UUID)

    def stop(self) -> None:
        self._running = False
        if self._server_socket is not None:
            try:
                self._server_socket.close()
            except Exception:
                pass

    # ---- server loop --------------------------------------------------------

    def _serve(self) -> None:
        try:
            import bluetooth  # pybluez2
        except ImportError:
            logger.error(
                "pybluez2 is not installed — Bluetooth bridge disabled. "
                "Install with: pip install pybluez2"
            )
            return

        try:
            server = bluetooth.BluetoothSocket(bluetooth.RFCOMM)
            server.bind(("", bluetooth.PORT_ANY))
            server.listen(1)
            port = server.getsockname()[1]
            self._server_socket = server

            bluetooth.advertise_service(
                server,
                _SERVICE_NAME,
                service_id=_SPP_UUID,
                service_classes=[_SPP_UUID, bluetooth.SERIAL_PORT_CLASS],
                profiles=[bluetooth.SERIAL_PORT_PROFILE],
            )
            logger.info(
                "Bluetooth RFCOMM bridge listening on RFCOMM port %d "
                "(service '%s', UUID=%s)",
                port,
                _SERVICE_NAME,
                _SPP_UUID,
            )

            while self._running:
                try:
                    client_socket, client_addr = server.accept()
                except Exception as exc:
                    if self._running:
                        logger.warning("BT accept() failed: %s", exc)
                    break
                logger.info("Bluetooth phone connected from %s", client_addr)
                self._handle_client(client_socket)

        except Exception as exc:
            logger.error("Bluetooth bridge fatal error: %s", exc, exc_info=True)
        finally:
            logger.info("Bluetooth RFCOMM bridge stopped")

    # ---- per-connection handler ---------------------------------------------

    def _handle_client(self, client_socket: Any) -> None:
        """Read newline-delimited JSON frames from the phone and dispatch each
        one to PhoneDeviceChannel via the asyncio event loop."""
        assert self._loop is not None

        from app.services.device_channel import get_phone_channel

        adapter = _BluetoothSocketAdapter(client_socket, self._loop)
        channel = get_phone_channel()
        registered = False
        buffer = b""

        try:
            while self._running:
                try:
                    chunk = client_socket.recv(4096)
                except Exception:
                    break
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line_bytes, buffer = buffer.split(b"\n", 1)
                    line = line_bytes.strip().decode("utf-8", errors="replace")
                    if not line:
                        continue
                    try:
                        raw = json.loads(line)
                    except json.JSONDecodeError as exc:
                        logger.warning("BT: invalid JSON frame: %s", exc)
                        continue

                    frame_type = raw.get("type")
                    try:
                        if frame_type == "register":
                            registered = self._dispatch_register(channel, adapter, raw)
                        elif frame_type == "event" and registered:
                            self._dispatch_event(channel, adapter, raw)
                        elif frame_type == "event_batch" and registered:
                            self._dispatch_event_batch(channel, adapter, raw)
                        elif frame_type == "heartbeat" and registered:
                            self._dispatch_heartbeat(channel, raw)
                        elif frame_type == "command_ack" and registered:
                            self._dispatch_command_ack(channel, raw)
                        else:
                            logger.debug("BT: ignoring frame type=%r registered=%s", frame_type, registered)
                    except Exception as exc:
                        logger.warning("BT: error dispatching frame type=%r: %s", frame_type, exc)

        finally:
            if registered:
                future = asyncio.run_coroutine_threadsafe(
                    channel.disconnect(adapter), self._loop
                )
                try:
                    future.result(timeout=5.0)
                except Exception:
                    pass
            try:
                client_socket.close()
            except Exception:
                pass
            logger.info("Bluetooth phone disconnected")

    # ---- frame dispatchers --------------------------------------------------

    def _dispatch_register(self, channel: Any, adapter: _BluetoothSocketAdapter, raw: dict) -> bool:
        from app.schemas.device_protocol import PhoneRegistration
        from pydantic import ValidationError

        try:
            registration = PhoneRegistration.model_validate(raw)
        except ValidationError as exc:
            logger.warning("BT: invalid register frame: %s", exc)
            return False

        future = asyncio.run_coroutine_threadsafe(
            self._async_register(channel, adapter, registration), self._loop
        )
        try:
            return future.result(timeout=10.0)
        except Exception as exc:
            logger.warning("BT: register dispatch failed: %s", exc)
            return False

    async def _async_register(self, channel: Any, adapter: _BluetoothSocketAdapter, registration: Any) -> bool:
        ack = await channel.handle_registration(adapter, registration)
        await adapter.send_text(ack.model_dump_json(by_alias=True))
        return ack.accepted

    def _dispatch_event(self, channel: Any, adapter: _BluetoothSocketAdapter, raw: dict) -> None:
        from app.schemas.device_protocol import PhoneEventEnvelope

        envelope = PhoneEventEnvelope.model_validate(raw)
        future = asyncio.run_coroutine_threadsafe(
            self._async_event(channel, adapter, envelope), self._loop
        )
        future.result(timeout=10.0)

    async def _async_event(self, channel: Any, adapter: _BluetoothSocketAdapter, envelope: Any) -> None:
        event_ack = await channel.handle_event(envelope)
        await adapter.send_text(event_ack.model_dump_json(by_alias=True))

    def _dispatch_event_batch(self, channel: Any, adapter: _BluetoothSocketAdapter, raw: dict) -> None:
        from app.schemas.device_protocol import PhoneEventBatch

        batch = PhoneEventBatch.model_validate(raw)
        future = asyncio.run_coroutine_threadsafe(
            self._async_event_batch(channel, adapter, batch), self._loop
        )
        future.result(timeout=30.0)

    async def _async_event_batch(self, channel: Any, adapter: _BluetoothSocketAdapter, batch: Any) -> None:
        for envelope in batch.events:
            event_ack = await channel.handle_event(envelope)
            await adapter.send_text(event_ack.model_dump_json(by_alias=True))

    def _dispatch_heartbeat(self, channel: Any, raw: dict) -> None:
        from app.schemas.device_protocol import HeartbeatFrame

        heartbeat = HeartbeatFrame.model_validate(raw)
        future = asyncio.run_coroutine_threadsafe(
            channel.handle_heartbeat(heartbeat), self._loop
        )
        future.result(timeout=5.0)

    def _dispatch_command_ack(self, channel: Any, raw: dict) -> None:
        from app.schemas.device_protocol import CommandAckIn

        ack = CommandAckIn.model_validate(raw)
        future = asyncio.run_coroutine_threadsafe(
            channel.handle_command_ack(ack), self._loop
        )
        future.result(timeout=5.0)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def start_bluetooth_bridge(loop: asyncio.AbstractEventLoop) -> BluetoothBridge:
    """Create and start the module-level [BluetoothBridge] singleton.

    Call once from the FastAPI lifespan handler when
    ``SEVENTH_SENSE_BLUETOOTH_ENABLED=true``. Returns the bridge instance
    (useful for testing / manual stop).
    """
    global _bridge
    if _bridge is not None:
        logger.warning("start_bluetooth_bridge() called more than once; ignoring")
        return _bridge
    _bridge = BluetoothBridge()
    _bridge.start(loop)
    return _bridge


def stop_bluetooth_bridge() -> None:
    """Stop the module-level bridge (called from the FastAPI lifespan shutdown)."""
    global _bridge
    if _bridge is not None:
        _bridge.stop()
        _bridge = None


def get_bluetooth_bridge() -> BluetoothBridge | None:
    """Return the running bridge instance, or None if not started."""
    return _bridge
