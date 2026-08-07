"""Outbound-polled command channel for the Arduino UNO Q.

Some venue and guest Wi-Fi networks allow devices to initiate connections to
the laptop but reject laptop-initiated connections between clients.  The UNO Q
therefore polls this bounded, in-memory queue over the same outbound path used
for telemetry.  Commands expire quickly so a device that was offline cannot
apply stale ambient-output state after it reconnects.
"""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Any
from uuid import uuid4


class ArduinoCommandChannel:
    def __init__(self, *, max_commands: int = 32, ttl_seconds: int = 120) -> None:
        self._commands: deque[dict[str, Any]] = deque(maxlen=max_commands)
        self._ttl = timedelta(seconds=ttl_seconds)
        self._lock = Lock()

    def enqueue(
        self,
        command: str,
        value: str | int,
        *,
        device_id: str = "unoq-01",
    ) -> dict[str, Any]:
        item = {
            "command_id": str(uuid4()),
            "device_id": device_id,
            "command": command,
            "value": value,
            "created_at": datetime.now(UTC),
        }
        with self._lock:
            self._commands.append(item)
        return item.copy()

    def poll(self, device_id: str) -> dict[str, Any] | None:
        cutoff = datetime.now(UTC) - self._ttl
        with self._lock:
            retained: deque[dict[str, Any]] = deque(maxlen=self._commands.maxlen)
            match: dict[str, Any] | None = None
            while self._commands:
                item = self._commands.popleft()
                if item["created_at"] < cutoff:
                    continue
                if match is None and item["device_id"] == device_id:
                    match = item
                else:
                    retained.append(item)
            self._commands = retained
        return match.copy() if match else None

    def reset(self) -> None:
        with self._lock:
            self._commands.clear()


_channel = ArduinoCommandChannel()


def get_arduino_channel() -> ArduinoCommandChannel:
    return _channel
