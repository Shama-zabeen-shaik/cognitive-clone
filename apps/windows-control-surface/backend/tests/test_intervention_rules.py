from datetime import UTC, datetime, timedelta

import yaml

from app.core.paths import backend_config_dir
from app.inference.intervention_rules import InterventionRuleEngine


def _engine():
    with open(backend_config_dir() / "intervention_thresholds.yaml", encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    return InterventionRuleEngine(config=config)


def test_single_isolated_high_reading_does_not_trigger():
    engine = _engine()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    decision = engine.evaluate({"cognitive_load": 95}, {}, now)
    assert decision.should_trigger is False


def test_sustained_high_reading_triggers():
    engine = _engine()
    start = datetime(2026, 1, 1, tzinfo=UTC)
    min_consecutive = engine.config["persistence"]["min_consecutive_high_predictions"]
    min_sustained = engine.config["persistence"]["min_sustained_seconds"]
    decision = None
    for i in range(min_consecutive + 2):
        now = start + timedelta(seconds=i * (min_sustained // min_consecutive + 5))
        decision = engine.evaluate({"cognitive_load": 95}, {}, now)
    assert decision.should_trigger is True
    assert decision.category == "protect_focus"


def test_cooldown_suppresses_immediate_retrigger():
    engine = _engine()
    start = datetime(2026, 1, 1, tzinfo=UTC)
    min_consecutive = engine.config["persistence"]["min_consecutive_high_predictions"]
    min_sustained = engine.config["persistence"]["min_sustained_seconds"]
    step = min_sustained // min_consecutive + 5
    now = start
    for i in range(min_consecutive + 2):
        now = start + timedelta(seconds=i * step)
        decision = engine.evaluate({"cognitive_load": 95}, {}, now)
    assert decision.should_trigger is True
    engine.start_cooldown("protect_focus", now)

    decision_after = engine.evaluate({"cognitive_load": 95}, {}, now + timedelta(seconds=1))
    assert decision_after.should_trigger is False


def test_proximity_cue_requires_a_sustained_pattern():
    engine = _engine()
    start = datetime(2026, 1, 1, tzinfo=UTC)

    first = engine.evaluate({}, {"too_close_ratio": 0.9}, start)
    second = engine.evaluate({}, {"too_close_ratio": 0.9}, start + timedelta(seconds=15))
    third = engine.evaluate({}, {"too_close_ratio": 0.9}, start + timedelta(seconds=30))

    assert first.should_trigger is False
    assert second.should_trigger is False
    assert third.should_trigger is True
    assert third.category == "posture_adjustment"
    assert "sustained for 30s" in (third.trigger_reason or "")


def test_brief_lean_in_resets_proximity_persistence():
    engine = _engine()
    start = datetime(2026, 1, 1, tzinfo=UTC)

    engine.evaluate({}, {"too_close_ratio": 0.9}, start)
    engine.evaluate({}, {"too_close_ratio": 0.1}, start + timedelta(seconds=15))
    decision = engine.evaluate({}, {"too_close_ratio": 0.9}, start + timedelta(seconds=30))

    assert decision.should_trigger is False
