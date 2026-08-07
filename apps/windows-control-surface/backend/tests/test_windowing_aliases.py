from datetime import UTC, datetime, timedelta

import pytest

from app.features.windowing import SignalWindowBuffer, WindowConfig


def test_hardware_signals_are_mirrored_into_canonical_features():
    now = datetime.now(UTC)
    buffer = SignalWindowBuffer(config=WindowConfig(size_seconds=60))

    buffer.ingest("distance.mm", now, 548.0)
    buffer.ingest("thermo.celsius", now, 27.2)
    buffer.ingest("thermo.humidity", now, 54.79)
    buffer.ingest("knob.intensity", now, 70.0)

    row = buffer.flush(now)

    assert row["distance.mm"] == pytest.approx(548.0)
    assert row["screen_distance_mean_cm"] == pytest.approx(54.8)
    assert row["screen_distance_min_cm"] == pytest.approx(54.8)
    assert row["ambient_temperature_mean_c"] == pytest.approx(27.2)
    assert row["ambient_humidity_mean_percent"] == pytest.approx(54.79)
    assert row["knob_self_report"] == pytest.approx(7.0)


def test_slow_environmental_values_are_held_with_bounded_age():
    now = datetime.now(UTC)
    buffer = SignalWindowBuffer(config=WindowConfig(size_seconds=60))
    buffer.ingest("thermo.humidity", now, 54.79)

    held = buffer.flush(now + timedelta(seconds=90))
    expired = buffer.flush(now + timedelta(seconds=301))

    assert held["ambient_humidity_mean_percent"] == pytest.approx(54.79)
    assert held["ambient_humidity_mean_percent__age_seconds"] == pytest.approx(90.0)
    assert held["ambient_humidity_mean_percent__missing_ratio"] == 0.0
    assert expired["ambient_humidity_mean_percent__missing_ratio"] == 1.0
