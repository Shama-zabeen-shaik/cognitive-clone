from __future__ import annotations

from app.inference.fusion import fuse_dashboard_scores


def test_missing_model_evidence_uses_safe_score_defaults() -> None:
    scores = fuse_dashboard_scores(
        {},
        {
            "cognitive_load": {"sources": {"overload_binary": 1.0}},
            "fatigue_risk": {"sources": {"fatigue_binary": 1.0}},
            "focus_stability": {
                "sources": {"focus_decline_binary": 1.0},
                "invert": True,
            },
        },
    )

    assert scores == {
        "cognitive_load": 0.0,
        "fatigue_risk": 0.0,
        "focus_stability": 100.0,
    }
