"""Mobile relay abstraction for watch → phone → backend routing.

Implements the relay abstraction described in the prompt:
- Preserves watch deviceId (does not disguise watch events as phone events)
- Adds relay_timestamp metadata without replacing watch timestamps
- Protects the existing phone event stream
- Routes commands only to the intended watch
- Relays watch command acknowledgments
- Exposes relay failures clearly

When real watch-to-phone tooling is verified for the WRD6100, replace
_relay_event() with actual phone relay logic. Until then, this module
simulates the relay path by routing directly to the backend WebSocket
channel with transport_mode=mobile_relay.

No real watch-to-phone transport is verified for the WRD6100 DVT1.1 in
this repository. This is documented in docs/watch-real-device-validation.md.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable, Optional

from .models import (
    WatchCommandAck,
    WatchFeatureEvent,
    WatchInterventionCommand,
    WatchTransportMode,
)
from .transport import MobileRelayWatchTransport

logger = logging.getLogger(__name__)


class WatchPhoneRelay:
    """Simulated phone relay for watch events.

    In this implementation, the relay routes directly to the backend
    WebSocket channel with transport_mode=mobile_relay, since no real
    watch-to-phone transport is verified for the WRD6100.

    When real tooling is verified:
    1. Replace _relay_event() with actual phone relay logic
    2. Preserve watch deviceId in all relayed events
    3. Add relay_timestamp without replacing watch sample_timestamp
    4. Route commands phone → watch
    5. Return watch command acks watch → phone → backend
    """

    def __init__(
        self,
        watch_device_id: str,
        watch_device_name: str,
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/watch/ws",
        command_callback: Callable[[WatchInterventionCommand], None] | None = None,
    ) -> None:
        self._watch_device_id = watch_device_id
        self._transport = MobileRelayWatchTransport(
            device_id=watch_device_id,
            device_name=watch_device_name,
            backend_url=backend_url,
            command_callback=command_callback,
        )
        self._relay_failures: int = 0
        self._relay_successes: int = 0

    async def connect(self) -> bool:
        """Connect the relay to the backend."""
        connected = await self._transport.connect()
        if connected:
            logger.info(
                "[RELAY] Watch phone relay connected for device_id=%s (transport=mobile_relay, simulated)",
                self._watch_device_id,
            )
        else:
            logger.error(
                "[RELAY] Watch phone relay failed to connect for device_id=%s",
                self._watch_device_id,
            )
        return connected

    async def relay_event(self, event: WatchFeatureEvent) -> bool:
        """Relay a watch feature event through the phone to the backend.

        Preserves watch deviceId and sample_timestamp.
        Adds relay_timestamp metadata.
        Does NOT disguise watch events as phone events.
        """
        if event.device_id != self._watch_device_id:
            logger.warning(
                "[RELAY] Refusing to relay event for wrong device_id=%s (expected %s)",
                event.device_id,
                self._watch_device_id,
            )
            return False

        # Add relay timestamp (does not replace watch sample_timestamp)
        import copy
        relayed = copy.copy(event)
        relayed.relay_timestamp = datetime.now(timezone.utc)
        relayed.transport_mode = WatchTransportMode.mobile_relay

        success = await self._transport.send_feature_event(relayed)
        if success:
            self._relay_successes += 1
        else:
            self._relay_failures += 1
            logger.warning(
                "[RELAY] Failed to relay event %s for device_id=%s",
                event.event_id,
                event.device_id,
            )
        return success

    async def relay_command_ack(self, ack: WatchCommandAck) -> None:
        """Relay a watch command acknowledgment back to the backend."""
        await self._transport._inner.send_command_ack(ack)

    async def disconnect(self) -> None:
        await self._transport.disconnect()

    @property
    def connected(self) -> bool:
        return self._transport.connected

    def relay_diagnostics(self) -> dict:
        return {
            "watch_device_id": self._watch_device_id,
            "connected": self.connected,
            "relay_successes": self._relay_successes,
            "relay_failures": self._relay_failures,
            "transport_mode": "mobile_relay",
            "note": (
                "No real watch-to-phone transport is verified for the WRD6100 DVT1.1. "
                "This relay routes directly to the backend WebSocket channel with "
                "transport_mode=mobile_relay. See docs/watch-real-device-validation.md."
            ),
        }
