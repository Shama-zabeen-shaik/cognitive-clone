from datetime import UTC, datetime

import pytest

from app.features.signal_normalization import normalize_for_model
from app.schemas.events import DeviceType, LiveSignalEvent, SourceMode


def event(signal_type: str, value: float, unit: str | None = None) -> LiveSignalEvent:
    return LiveSignalEvent(
        device_id="unoq-01",
        device_type=DeviceType.arduino,
        timestamp=datetime.now(UTC),
        signal_type=signal_type,
        value=value,
        unit=unit,
        source_mode=SourceMode.live,
    )


@pytest.mark.parametrize(
    ("native_type", "native_value", "native_unit", "canonical_type", "canonical_value", "canonical_unit"),
    [
        ("distance.mm", 640.0, "mm", "screen_distance_cm", 64.0, "cm"),
        ("thermo.celsius", 23.75, "C", "ambient_temperature_mean_c", 23.75, "celsius"),
        ("knob.intensity", 67.0, None, "knob_self_report", 6.7, "unitless_0_10"),
    ],
)
def test_arduino_native_signals_are_normalized_for_scoring(
    native_type: str,
    native_value: float,
    native_unit: str | None,
    canonical_type: str,
    canonical_value: float,
    canonical_unit: str,
) -> None:
    normalized = normalize_for_model(event(native_type, native_value, native_unit))

    assert normalized is not None
    assert normalized.signal_type == canonical_type
    assert normalized.value == pytest.approx(canonical_value)
    assert normalized.unit == canonical_unit


@pytest.mark.parametrize(
    "signal_type",
    ["button.helpful", "button.not_helpful", "button.calibrate_distance"],
)
def test_arduino_buttons_do_not_leak_into_predictive_features(signal_type: str) -> None:
    assert normalize_for_model(event(signal_type, 1.0)) is None


def test_non_arduino_signal_passes_through_unchanged() -> None:
    phone_event = LiveSignalEvent(
        device_id="phone-01",
        device_type=DeviceType.phone,
        timestamp=datetime.now(UTC),
        signal_type="context_switch_rate",
        value=4.5,
        unit="count_per_min",
        source_mode=SourceMode.live,
    )

    normalized = normalize_for_model(phone_event)

    assert normalized is not None
    assert normalized.signal_type == "context_switch_rate"
    assert normalized.value == pytest.approx(4.5)
    assert normalized.unit == "count_per_min"
