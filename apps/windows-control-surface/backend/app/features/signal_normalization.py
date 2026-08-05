"""Normalize device-native signals before they enter model feature windows.

The persisted event remains unchanged for auditability.  This adapter only
changes the name/unit/value used by the live scoring path, keeping firmware
transport concerns separate from the canonical ML feature schema.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.events import DeviceType, LiveSignalEvent


@dataclass(frozen=True)
class ModelSignal:
    signal_type: str
    value: float
    unit: str | None


def normalize_for_model(event: LiveSignalEvent) -> ModelSignal | None:
    """Return a canonical scoring signal, or ``None`` for outcome-only events."""
    if event.device_type != DeviceType.arduino:
        return ModelSignal(event.signal_type, event.value, event.unit)

    if event.signal_type == "distance.mm":
        return ModelSignal("screen_distance_cm", event.value / 10.0, "cm")
    if event.signal_type == "thermo.celsius":
        return ModelSignal("ambient_temperature_mean_c", event.value, "celsius")
    if event.signal_type == "knob.intensity":
        return ModelSignal("knob_self_report", event.value / 10.0, "unitless_0_10")

    # Buttons are intervention outcomes, not predictive model features.
    # They are intentionally excluded here and will be routed through the
    # intervention feedback state machine in the next integration slice.
    if event.signal_type.startswith("button."):
        return None

    # Unknown Arduino signals remain observable in history, but do not enter
    # a model under an unreviewed feature name.
    return None
