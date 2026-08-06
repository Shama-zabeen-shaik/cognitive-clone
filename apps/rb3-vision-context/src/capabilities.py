"""RB3 capability discovery and state management.

Implements the capability model required by the prompt:
- verified_available / verified_unavailable / permission_denied /
  temporarily_unavailable / unsupported / unknown / simulated

The RB3 Gen 2 Vision Kit has no verified camera/vision-pipeline SDK binding
in this repository (no camera device path, no QIM/QNN SDK invocation, no
NPU execution has been verified against actual hardware or installed
tooling). All capabilities are therefore reported as 'simulated' in mock
mode and 'unknown' in the real-hardware stub. No capability is inferred
from the device model name alone.

Real hardware bindings must be added only after the required tool, SDK, API
or transport is verified through files available in the repository, supplied
documentation, installed tooling or actual device inspection.
"""

from __future__ import annotations

from typing import Dict

try:
    from .models import Rb3Capability, Rb3CapabilityName, Rb3CapabilityState
except ImportError:
    from models import Rb3Capability, Rb3CapabilityName, Rb3CapabilityState  # type: ignore[no-redef]


# ---------------------------------------------------------------------------
# Simulated capability set (mock mode)
# ---------------------------------------------------------------------------

MOCK_CAPABILITIES: list[Rb3Capability] = [
    Rb3Capability(
        name=Rb3CapabilityName.camera_frame_capture.value,
        state=Rb3CapabilityState.simulated,
        notes="Simulated frame capture — no real camera device path verified",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.ambient_light_estimation.value,
        state=Rb3CapabilityState.simulated,
        notes="Simulated ambient lux estimation",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.motion_load_estimation.value,
        state=Rb3CapabilityState.simulated,
        notes="Simulated frame-to-frame motion/activity load estimation",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.presence_detection.value,
        state=Rb3CapabilityState.simulated,
        notes="Simulated generic (non-identifying) presence detection",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.posture_proxy_estimation.value,
        state=Rb3CapabilityState.simulated,
        notes="Simulated posture-proxy scores (slouch/head-forward) — not a pose-estimation model claim",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.on_device_frame_discard.value,
        state=Rb3CapabilityState.simulated,
        notes="Simulated capture->derive->discard loop; no frame is ever stored or transmitted",
    ),
    # Not simulated — would require verified SDK/hardware
    Rb3Capability(
        name=Rb3CapabilityName.npu_inference.value,
        state=Rb3CapabilityState.unknown,
        notes="QIM/QNN SDK / NPU execution not verified on this repository — not simulated",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.background_capture.value,
        state=Rb3CapabilityState.unknown,
        notes="Continuous background capture service not verified — not simulated",
    ),
    Rb3Capability(
        name=Rb3CapabilityName.direct_wifi.value,
        state=Rb3CapabilityState.unknown,
        notes="Direct Wi-Fi transport not verified — not simulated",
    ),
]


# ---------------------------------------------------------------------------
# Real-hardware capability set (stub — all unknown until verified)
# ---------------------------------------------------------------------------

REAL_HARDWARE_CAPABILITIES: list[Rb3Capability] = [
    Rb3Capability(
        name=cap.name,
        state=Rb3CapabilityState.unknown,
        notes="Real RB3 Gen 2 Vision Kit access is not configured until verified tooling is available.",
    )
    for cap in MOCK_CAPABILITIES
]


# ---------------------------------------------------------------------------
# CapabilityManager
# ---------------------------------------------------------------------------


class CapabilityManager:
    """Tracks the current capability state for an RB3 session.

    In mock mode: all simulated capabilities are reported as simulated.
    In real-hardware mode: all capabilities start as unknown and must be
    updated by the real adapter after verification.

    The app must never infer that a capability exists based only on the
    device model name.
    """

    def __init__(self, simulated: bool = True) -> None:
        self._simulated = simulated
        self._capabilities: Dict[str, Rb3Capability] = {}
        initial = MOCK_CAPABILITIES if simulated else REAL_HARDWARE_CAPABILITIES
        for cap in initial:
            self._capabilities[cap.name] = cap

    def get_all(self) -> list[Rb3Capability]:
        return list(self._capabilities.values())

    def get(self, name: str) -> Rb3Capability | None:
        return self._capabilities.get(name)

    def is_available(self, name: str) -> bool:
        cap = self._capabilities.get(name)
        if cap is None:
            return False
        return cap.state in (
            Rb3CapabilityState.verified_available,
            Rb3CapabilityState.simulated,
        )

    def update(self, name: str, state: Rb3CapabilityState, notes: str | None = None) -> None:
        """Update a capability state after real verification."""
        if name in self._capabilities:
            existing = self._capabilities[name]
            self._capabilities[name] = Rb3Capability(
                name=name,
                state=state,
                required_user_action=existing.required_user_action,
                notes=notes or existing.notes,
            )
        else:
            self._capabilities[name] = Rb3Capability(name=name, state=state, notes=notes)

    def summary(self) -> dict:
        """Human-readable capability summary for logs and dashboard."""
        return {
            cap.name: {
                "state": cap.state.value,
                "notes": cap.notes,
            }
            for cap in self._capabilities.values()
        }
