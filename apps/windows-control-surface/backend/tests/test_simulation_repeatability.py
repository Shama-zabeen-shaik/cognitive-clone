import numpy as np

from app.simulation.scenarios import build_tick_events


def test_same_seed_produces_identical_sequence():
    rng1 = np.random.default_rng(7)
    rng2 = np.random.default_rng(7)
    seq1 = [build_tick_events("rising_context_switch_overload", frac, rng1) for frac in (0.0, 0.25, 0.5, 0.75, 1.0)]
    seq2 = [build_tick_events("rising_context_switch_overload", frac, rng2) for frac in (0.0, 0.25, 0.5, 0.75, 1.0)]
    assert seq1 == seq2


def test_different_seed_produces_different_sequence():
    rng1 = np.random.default_rng(1)
    rng2 = np.random.default_rng(2)
    seq1 = build_tick_events("prolonged_fatigue", 0.5, rng1)
    seq2 = build_tick_events("prolonged_fatigue", 0.5, rng2)
    assert seq1 != seq2


def test_all_eight_required_scenarios_exist():
    from app.simulation.engine import load_scenario_config

    config = load_scenario_config()
    keys = {s["key"] for s in config["scenarios"]}
    expected = {
        "normal_focused_work",
        "rising_context_switch_overload",
        "prolonged_fatigue",
        "poor_posture_close_screen",
        "pre_meeting_pressure",
        "recovery_after_intervention",
        "missing_sensor",
        "device_disconnect",
    }
    assert expected <= keys
    rng = np.random.default_rng(1)
    for key in expected:
        events = build_tick_events(key, 0.5, rng)
        assert isinstance(events, list)
