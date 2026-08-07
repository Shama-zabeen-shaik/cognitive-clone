from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from app.schemas.events import DeviceState, DeviceType, SourceMode
from app.services.live_state import LiveStateService


def _state(device_id: str, device_type: DeviceType) -> DeviceState:
    return DeviceState(
        device_id=device_id,
        device_type=device_type,
        connected=True,
        mode=SourceMode.live,
        last_event_timestamp=datetime.now(UTC),
    )


def test_duplicate_watch_sessions_count_as_one_modality():
    service = LiveStateService(MagicMock())
    service.device_states = {
        "watch-old": _state("watch-old", DeviceType.watch),
        "watch-new": _state("watch-new", DeviceType.watch),
    }
    service._latest_device_quality = {"watch-old": 0.2, "watch-new": 0.9}
    service._latest_device_baseline_maturity = {"watch-old": 0.2, "watch-new": 0.8}

    _, breakdown = service._confidence({}, {"watch-old": 10.0, "watch-new": 2.0})

    assert breakdown.fresh_modalities == 1
    assert breakdown.modality_coverage == 0.25
    assert breakdown.signal_quality == pytest.approx(0.9)
    assert breakdown.baseline_maturity == pytest.approx(0.8)


def test_missing_baseline_does_not_inherit_other_modality_maturity():
    service = LiveStateService(MagicMock())
    service.device_states = {
        "watch": _state("watch", DeviceType.watch),
        "arduino": _state("arduino", DeviceType.arduino),
    }
    service._latest_device_quality = {"watch": 1.0, "arduino": 1.0}
    service._latest_device_baseline_maturity = {"watch": 1.0}

    _, breakdown = service._confidence({}, {"watch": 1.0, "arduino": 1.0})

    assert breakdown.fresh_modalities == 2
    assert breakdown.baseline_maturity == pytest.approx(0.5)


def test_arduino_distance_is_labeled_as_uncalibrated_proximity():
    service = LiveStateService(MagicMock())
    service.device_states = {"arduino": _state("arduino", DeviceType.arduino)}

    evidence = service._live_evidence(
        {"screen_distance_mean_cm": 55.2},
        {"arduino": 1.0},
    )

    assert len(evidence) == 1
    assert evidence[0].label == "Proximity estimate"
    assert evidence[0].display_value == "55 cm · uncalibrated"
    assert "uncalibrated" in evidence[0].statement.lower()


def test_arduino_card_exposes_distance_temperature_and_humidity_separately():
    service = LiveStateService(MagicMock())
    service.inference_backend.latency_stats.last_latency_ms = None
    service.device_states = {"arduino": _state("arduino", DeviceType.arduino)}

    contributions = service._device_contributions(
        {
            "screen_distance_mean_cm": 51.2,
            "ambient_temperature_mean_c": 23.45,
            "ambient_humidity_mean_percent": 48.7,
        },
        {"arduino": 1.0},
        {},
    )
    arduino = next(item for item in contributions if item.device_type == "arduino")

    assert [(item.label, item.value) for item in arduino.metrics] == [
        ("Distance from screen", "51 cm"),
        ("Room temperature", "23.4°C"),
        ("Relative humidity", "49% RH"),
    ]


def test_phone_summary_remains_live_between_power_managed_publishes():
    service = LiveStateService(MagicMock())
    service.inference_backend.latency_stats.last_latency_ms = None
    service.device_states = {
        "phone": _state("phone", DeviceType.phone),
        "watch": _state("watch", DeviceType.watch),
    }

    _, breakdown = service._confidence({}, {"phone": 240.0, "watch": 240.0})
    contributions = service._device_contributions(
        {},
        {"phone": 240.0, "watch": 240.0},
        {},
    )
    by_type = {item.device_type: item for item in contributions}

    assert breakdown.fresh_modalities == 1
    assert by_type["phone"].connected is True
    assert by_type["phone"].status == "live"
    assert by_type["watch"].connected is False
    assert by_type["watch"].status == "stale"
