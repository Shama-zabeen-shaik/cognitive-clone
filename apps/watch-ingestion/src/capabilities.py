"""Watch capability discovery and state management.

Implements the capability model required by the prompt:
- verified_available / verified_unavailable / permission_denied /
  temporarily_unavailable / unsupported / unknown / simulated

The WRD6100 has no verified SDK binding in this repository. All capabilities
are therefore reported as 'simulated' in mock mode and 'unknown' in the
real-watch stub. No capability is inferred from the device model name alone.

Real hardware bindings must be added only after the required tool, SDK, API
or transport is verified through files available in the repository, supplied
documentation, installed tooling or actual device inspection.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict

try:
    from .models import WatchCapability, WatchCapabilityName, WatchCapabilityState
except ImportError:
    from models import WatchCapability, WatchCapabilityName, WatchCapabilityState  # type: ignore[no-redef]


# ---------------------------------------------------------------------------
# Simulated capability set (mock mode)
# ---------------------------------------------------------------------------

MOCK_CAPABILITIES: list[WatchCapability] = [
    WatchCapability(
        name=WatchCapabilityName.accelerometer.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated 3-axis accelerometer at 25 Hz",
    ),
    WatchCapability(
        name=WatchCapabilityName.gyroscope.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated gyroscope at 25 Hz",
    ),
    WatchCapability(
        name=WatchCapabilityName.step_activity.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated step count and activity classification",
    ),
    WatchCapability(
        name=WatchCapabilityName.heart_rate.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated HR trend and relative-to-baseline feature (not raw BPM stream)",
    ),
    WatchCapability(
        name=WatchCapabilityName.skin_temperature.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated skin-temperature trend (not raw °C stream)",
    ),
    WatchCapability(
        name=WatchCapabilityName.wear_detection.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated wear state",
    ),
    WatchCapability(
        name=WatchCapabilityName.battery.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated battery level 0.0–1.0",
    ),
    WatchCapability(
        name=WatchCapabilityName.haptic_actuator.value,
        state=WatchCapabilityState.simulated,
        notes="Haptic simulator — pulse timeline shown in dashboard; physical watch NOT vibrated",
    ),
    WatchCapability(
        name=WatchCapabilityName.background_sampling.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated continuous background sampling",
    ),
    WatchCapability(
        name=WatchCapabilityName.phone_relay.value,
        state=WatchCapabilityState.simulated,
        notes="Simulated phone relay via MobileRelayWatchTransport",
    ),
    # Not simulated — would require verified SDK
    WatchCapability(
        name=WatchCapabilityName.ambient_light.value,
        state=WatchCapabilityState.unknown,
        notes="Not verified on WRD6100 DVT1.1 — not simulated",
    ),
    WatchCapability(
        name=WatchCapabilityName.display_prompts.value,
        state=WatchCapabilityState.unknown,
        notes="Display API not verified — not simulated",
    ),
    WatchCapability(
        name=WatchCapabilityName.button_feedback.value,
        state=WatchCapabilityState.unknown,
        notes="Button/touch API not verified — not simulated",
    ),
    WatchCapability(
        name=WatchCapabilityName.direct_wifi.value,
        state=WatchCapabilityState.unknown,
        notes="Direct Wi-Fi transport not verified — not simulated",
    ),
]


# ---------------------------------------------------------------------------
# Real-hardware capability set (stub — all unknown until verified)
# ---------------------------------------------------------------------------

REAL_HARDWARE_CAPABILITIES: list[WatchCapability] = [
    WatchCapability(
        name=cap.name,
        state=WatchCapabilityState.unknown,
        notes="Real WRD6100 access is not configured until verified tooling is available.",
    )
    for cap in MOCK_CAPABILITIES
]


# ---------------------------------------------------------------------------
# CapabilityManager
# ---------------------------------------------------------------------------


class CapabilityManager:
    """Tracks the current capability state for a watch session.

    In mock mode: all simulated capabilities are reported as simulated.
    In real-hardware mode: all capabilities start as unknown and must be
    updated by the real adapter after verification.

    The app must never infer that a capability exists based only on the
    watch model name.
    """

    def __init__(self, simulated: bool = True) -> None:
        self._simulated = simulated
        self._capabilities: Dict[str, WatchCapability] = {}
        initial = MOCK_CAPABILITIES if simulated else REAL_HARDWARE_CAPABILITIES
        for cap in initial:
            self._capabilities[cap.name] = cap

    def get_all(self) -> list[WatchCapability]:
        return list(self._capabilities.values())

    def get(self, name: str) -> WatchCapability | None:
        return self._capabilities.get(name)

    def is_available(self, name: str) -> bool:
        cap = self._capabilities.get(name)
        if cap is None:
            return False
        return cap.state in (
            WatchCapabilityState.verified_available,
            WatchCapabilityState.simulated,
        )

    def update(self, name: str, state: WatchCapabilityState, notes: str | None = None) -> None:
        """Update a capability state after real verification."""
        if name in self._capabilities:
            existing = self._capabilities[name]
            self._capabilities[name] = WatchCapability(
                name=name,
                state=state,
                required_user_action=existing.required_user_action,
                notes=notes or existing.notes,
            )
        else:
            self._capabilities[name] = WatchCapability(name=name, state=state, notes=notes)

    def summary(self) -> dict:
        """Human-readable capability summary for logs and dashboard."""
        return {
            cap.name: {
                "state": cap.state.value,
                "notes": cap.notes,
            }
            for cap in self._capabilities.values()
        }
