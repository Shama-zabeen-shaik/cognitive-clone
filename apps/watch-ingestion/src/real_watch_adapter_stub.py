"""Real WRD6100 hardware adapter stub.

This stub fails clearly and never reports a connected watch or emits
fabricated live events.

Real WRD6100 access is not configured until verified tooling is available.

To implement real hardware support:
1. Verify the watch SDK, transport, and sensor APIs against actual device
   documentation and installed tooling.
2. Replace this stub with a real implementation that:
   - Uses only verified APIs
   - Reports capabilities as verified_available only after actual verification
   - Never fabricates live sensor data
3. Update docs/watch-real-device-validation.md with verification results.
4. Update apps/watch-ingestion/docs/hardware-notes.md capability table.
"""

from __future__ import annotations

import logging

from .capabilities import CapabilityManager
from .models import WatchCapabilityState, WatchCapabilityName

logger = logging.getLogger(__name__)

_STUB_MESSAGE = (
    "Real WRD6100 access is not configured until verified tooling is available."
)


class RealWatchAdapterStub:
    """Honest stub for unverified real WRD6100 hardware.

    All methods fail clearly. No capability is reported as available.
    No live events are emitted. No fabricated data is produced.
    """

    def __init__(self) -> None:
        self._capability_manager = CapabilityManager(simulated=False)
        logger.warning(
            "RealWatchAdapterStub initialized: %s", _STUB_MESSAGE
        )

    def is_available(self) -> bool:
        """Always False — real hardware not configured."""
        return False

    def get_capabilities(self) -> CapabilityManager:
        """Returns all capabilities as 'unknown'."""
        return self._capability_manager

    def connect(self) -> bool:
        logger.error("RealWatchAdapterStub.connect(): %s", _STUB_MESSAGE)
        return False

    def start_sensing(self) -> None:
        logger.error("RealWatchAdapterStub.start_sensing(): %s", _STUB_MESSAGE)

    def stop_sensing(self) -> None:
        logger.error("RealWatchAdapterStub.stop_sensing(): %s", _STUB_MESSAGE)

    def get_activity_level(self) -> None:
        logger.error("RealWatchAdapterStub.get_activity_level(): %s", _STUB_MESSAGE)
        return None

    def get_hr_trend(self) -> str:
        logger.error("RealWatchAdapterStub.get_hr_trend(): %s", _STUB_MESSAGE)
        return "unavailable"

    def get_skin_temp_trend(self) -> str:
        logger.error("RealWatchAdapterStub.get_skin_temp_trend(): %s", _STUB_MESSAGE)
        return "unavailable"

    def send_haptic(self, pattern: str) -> bool:
        logger.error("RealWatchAdapterStub.send_haptic(): %s", _STUB_MESSAGE)
        return False

    def get_battery_level(self) -> None:
        logger.error("RealWatchAdapterStub.get_battery_level(): %s", _STUB_MESSAGE)
        return None

    def readiness_report(self) -> dict:
        """Returns a readiness report for scripts/check-watch-readiness.ps1."""
        return {
            "available": False,
            "message": _STUB_MESSAGE,
            "capabilities": self._capability_manager.summary(),
            "verified_capabilities": [],
            "unverified_capabilities": [
                cap.name for cap in self._capability_manager.get_all()
            ],
            "action_required": (
                "Verify WRD6100 SDK, transport, and sensor APIs against actual "
                "device documentation and installed tooling before implementing "
                "real hardware support."
            ),
        }
