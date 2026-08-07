from datetime import date

from app.schemas.dashboard import CurrentState
from app.schemas.events import SourceMode
from app.services import workweek


def _state() -> CurrentState:
    return CurrentState(
        cognitive_load=42,
        fatigue_risk=31,
        focus_stability=68,
        intervention_urgency=29,
        state_label="steady",
        confidence=0.7,
        source_mode=SourceMode.live,
        active_devices=["phone"],
        signal_freshness_seconds={"phone": 2},
        top_contributing_factors=[],
        current_intervention_id=None,
        recovery_status=None,
        generated_at="2026-08-06T12:00:00Z",
    )


def test_workweek_starts_monday_and_never_fabricates_future_personal_data(monkeypatch):
    monkeypatch.setattr(
        workweek,
        "_load_research_reference",
        lambda: {
            "neutral": {"workload": 40, "posture": 20, "heart_rate": 68},
            "interruption": {"workload": 60, "posture": 35, "heart_rate": 73},
            "time_pressure": {"workload": 70, "posture": 45, "heart_rate": 78},
        },
    )

    overview = workweek.build_workweek(
        _state(), {"slouch_score_mean": 0.25, "heart_rate_mean": 71}, date(2026, 8, 6)
    )

    assert overview.week_start == "2026-08-03"
    assert [day.day_label for day in overview.days] == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    assert [day.provenance for day in overview.days] == ["research", "research", "research", "live", "pending"]
    assert overview.days[3].posture_score == 25
    assert overview.days[4].primary_score is None
    assert "not your history" in overview.days[0].source_label
