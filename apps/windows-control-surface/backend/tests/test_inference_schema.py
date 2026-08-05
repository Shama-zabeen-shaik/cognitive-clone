import pytest
from pydantic import ValidationError

from app.schemas.events import DeviceType, LiveSignalEvent, SourceMode


def test_live_signal_event_valid():
    event = LiveSignalEvent(
        device_id="arduino-desk-01",
        device_type=DeviceType.arduino,
        timestamp="2026-01-01T09:00:00Z",
        signal_type="screen_distance_mean_cm",
        value=37.4,
        unit="cm",
        quality=0.98,
        source_mode=SourceMode.simulated,
    )
    assert event.event_id
    assert event.value == 37.4


def test_live_signal_event_rejects_out_of_range_quality():
    with pytest.raises(ValidationError):
        LiveSignalEvent(
            device_id="d1",
            device_type=DeviceType.laptop,
            timestamp="2026-01-01T09:00:00Z",
            signal_type="typing_rate",
            value=180,
            quality=1.5,
        )


def test_live_signal_event_rejects_missing_required_field():
    with pytest.raises(ValidationError):
        LiveSignalEvent(device_id="d1", device_type=DeviceType.laptop, timestamp="2026-01-01T09:00:00Z")
