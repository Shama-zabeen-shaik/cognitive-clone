"""WS /api/v1/live connection manager.

Resolves the open TBD item in shared/protocol/websocket-events.md ("exact
envelope format") with a {"topic": ..., "payload": ...} envelope, using the
topic vocabulary already defined there (sensor.*, device.state,
intervention.dispatch) plus two dashboard-facing topics this app adds:
`dashboard.state` and `training.run_update`.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime

from fastapi import WebSocket

logger = logging.getLogger(__name__)


def _json_default(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Not serializable: {obj!r}")


class WebSocketHub:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._connections.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(ws)

    async def broadcast(self, topic: str, payload: dict) -> None:
        message = json.dumps(
            {"topic": topic, "payload": payload, "sent_at": datetime.now(UTC).isoformat()},
            default=_json_default,
        )
        async with self._lock:
            dead = []
            for ws in self._connections:
                try:
                    # A stale browser must never block a physical device's
                    # registration or feature acknowledgement.
                    await asyncio.wait_for(ws.send_text(message), timeout=0.75)
                except Exception:  # noqa: BLE001
                    dead.append(ws)
            for ws in dead:
                self._connections.discard(ws)

    @property
    def connection_count(self) -> int:
        return len(self._connections)


hub = WebSocketHub()
