"""Real RB3 Gen 2 Vision Kit hardware adapter stub.

This stub fails clearly and never reports a connected device or emits
fabricated live events.

Real RB3 access is not configured until verified tooling is available: no
camera device path, no QIM/QNN SDK invocation, no NPU execution has been
verified against actual device documentation, installed tooling, or files
present in this repository.

To implement real hardware support:
1. Verify the camera device path, vision-pipeline SDK, and NPU inference
   APIs against actual device documentation and installed tooling.
2. Replace this stub with a real implementation that:
   - Uses only verified APIs
   - Reports capabilities as verified_available only after actual verification
   - Never fabricates live sensor data
   - Preserves the capture -> derive -> discard frame pipeline invariant
     (see frame_pipeline.py) — no raw frame may ever be stored or
     transmitted
3. Update docs/rb3-real-device-validation.md with verification results.
4. Update apps/rb3-vision-context/docs/hardware-notes.md capability table.
"""

from __future__ import annotations

import logging

from .capabilities import CapabilityManager

logger = logging.getLogger(__name__)

_STUB_MESSAGE = (
    "Real RB3 Gen 2 Vision Kit access is not configured until verified "
    "tooling is available."
)

REAL_RB3_UNAVAILABLE_MESSAGE = _STUB_MESSAGE


class RealRb3AdapterStub:
    """Honest stub for unverified real RB3 Gen 2 Vision Kit hardware.

    All methods fail clearly. No capability is reported as available.
    No live events are emitted. No fabricated data is produced. No raw
    frame is ever created, stored, or returned.
    """

    def __init__(self) -> None:
        self._capability_manager = CapabilityManager(simulated=False)
        self._checked = False
        logger.warning("RealRb3AdapterStub initialized: %s", _STUB_MESSAGE)

    def is_available(self) -> bool:
        """Always False — real hardware not configured."""
        return False

    def get_capabilities(self) -> CapabilityManager:
        """Returns all capabilities as 'unknown'."""
        return self._capability_manager

    def connect(self) -> bool:
        logger.error("RealRb3AdapterStub.connect(): %s", _STUB_MESSAGE)
        return False

    def start_capture(self) -> None:
        logger.error("RealRb3AdapterStub.start_capture(): %s", _STUB_MESSAGE)

    def stop_capture(self) -> None:
        logger.error("RealRb3AdapterStub.stop_capture(): %s", _STUB_MESSAGE)

    def get_ambient_lux(self) -> None:
        logger.error("RealRb3AdapterStub.get_ambient_lux(): %s", _STUB_MESSAGE)
        return None

    def get_motion_load(self) -> None:
        logger.error("RealRb3AdapterStub.get_motion_load(): %s", _STUB_MESSAGE)
        return None

    def get_presence_detected(self) -> None:
        logger.error("RealRb3AdapterStub.get_presence_detected(): %s", _STUB_MESSAGE)
        return None

    def check_availability(self) -> tuple[bool, str]:
        """Returns (available, message). Always (False, <honest reason>)."""
        self._checked = True
        logger.warning(_STUB_MESSAGE)
        return False, _STUB_MESSAGE

    @property
    def was_checked(self) -> bool:
        return self._checked

    def readiness_report(self) -> dict:
        """Returns a readiness report for scripts/check-rb3-readiness.ps1."""
        return {
            "available": False,
            "message": _STUB_MESSAGE,
            "capabilities": self._capability_manager.summary(),
            "verified_capabilities": [],
            "unverified_capabilities": [
                cap.name for cap in self._capability_manager.get_all()
            ],
            "action_required": (
                "Verify the RB3 camera device path, vision-pipeline SDK "
                "(QIM/QNN), and NPU inference APIs against actual device "
                "documentation and installed tooling before implementing "
                "real hardware support. The capture->derive->discard "
                "invariant in frame_pipeline.py must be preserved by any "
                "real implementation."
            ),
        }
