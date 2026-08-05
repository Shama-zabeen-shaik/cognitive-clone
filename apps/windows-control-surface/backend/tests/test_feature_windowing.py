from datetime import UTC, datetime, timedelta

from app.features.windowing import SignalWindowBuffer


def test_distance_window_produces_mean_min_and_too_close_ratio() -> None:
    now = datetime.now(UTC)
    window = SignalWindowBuffer()
    for seconds, value in enumerate((55.0, 35.0, 25.0, 60.0)):
        window.ingest("screen_distance_cm", now - timedelta(seconds=seconds), value)

    features = window.flush(now)

    assert features["screen_distance_mean_cm"] == 43.75
    assert features["screen_distance_min_cm"] == 25.0
    assert features["too_close_ratio"] == 0.5


def test_knob_uses_latest_check_in_instead_of_window_average() -> None:
    now = datetime.now(UTC)
    window = SignalWindowBuffer()
    window.ingest("knob_self_report", now - timedelta(seconds=2), 2.0)
    window.ingest("knob_self_report", now - timedelta(seconds=1), 8.0)

    features = window.flush(now)

    assert features["knob_self_report"] == 8.0


def test_explicit_distance_calibration_uses_personal_baseline() -> None:
    now = datetime.now(UTC)
    window = SignalWindowBuffer()
    for seconds, value in enumerate((58.0, 60.0, 62.0)):
        window.ingest("screen_distance_cm", now - timedelta(seconds=seconds), value)

    baseline = window.calibrate_screen_distance(now)
    features = window.flush(now)

    assert baseline == 60.0
    assert features["screen_distance_baseline_cm"] == 60.0
    assert features["screen_distance_personal_threshold_cm"] == 48.0
    assert features["screen_distance_delta_from_baseline_cm"] == 0.0
    assert features["too_close_ratio"] == 0.0


def test_distance_calibration_requires_a_recent_valid_sample() -> None:
    now = datetime.now(UTC)
    window = SignalWindowBuffer()

    assert window.calibrate_screen_distance(now) is None
    assert window.screen_distance_threshold_cm == 40.0
