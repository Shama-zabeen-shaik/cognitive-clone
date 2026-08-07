"""Regression tests for RB3 WebSocket transport acknowledgement routing."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import pytest

from models import Rb3FeatureEvent, Rb3TransportMode
from transport import DirectBackendRb3Transport


class _AckingWebSocket:
    """Minimal WebSocket double with a server-style feature ACK."""

    def __init__(self) -> None:
        self._incoming: asyncio.Queue[str] = asyncio.Queue()
        self.closed = False

    async def send(self, payload: str) -> None:
        frame = json.loads(payload)
        if frame.get("type") == "rb3_feature":
            await self._incoming.put(
                json.dumps(
                    {
                        "type": "rb3_feature_ack",
                        "eventId": frame["eventId"],
                        "status": "accepted",
                    }
                )
            )

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        return await self._incoming.get()

    async def close(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_feature_ack_is_routed_by_single_receive_loop() -> None:
    """Sending a feature must not call recv() alongside the receive loop."""
    transport = DirectBackendRb3Transport(
        device_id="rb3-transport-test",
        device_name="RB3 transport test",
    )
    websocket = _AckingWebSocket()
    transport._ws = websocket
    transport._connected = True
    transport._session_id = "session-test"
    transport._session_token = "token-test"
    transport._recv_task = asyncio.create_task(transport._receive_loop())

    event = Rb3FeatureEvent(
        device_id="rb3-transport-test",
        session_id="session-test",
        session_token="token-test",
        sequence_number=1,
        sample_timestamp=datetime.now(timezone.utc),
        transport_mode=Rb3TransportMode.mock,
        frame_captured=True,
        frame_discarded=True,
    )

    assert await transport.send_feature_event(event) is True
    assert transport._queue.active_count == 0

    await transport.disconnect()
    assert websocket.closed is True

