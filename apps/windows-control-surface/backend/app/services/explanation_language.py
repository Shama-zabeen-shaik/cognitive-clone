"""Careful, non-clinical phrasing for dashboard explanations.

Per the CLAUDE spec's Good/Bad examples: describe contributing *signals*,
never assert a diagnosis or a single-cause claim about the user's internal
state (e.g. never "you are stressed because your heart rate is high").
"""

from __future__ import annotations

from app.schemas.dashboard import ContributingFactor

DISPLAY_LABELS: dict[str, str] = {
    "context_switch_rate": "elevated context switching",
    "application_switch_count": "frequent application switching",
    "continuous_work_minutes": "prolonged continuous work duration",
    "minutes_since_break": "time since your last break",
    "typing_error_rate": "increased typing corrections",
    "idle_ratio": "periods of inactivity",
    "screen_distance_mean_cm": "screen distance",
    "too_close_ratio": "reduced screen distance",
    "slouch_score_mean": "posture deviation",
    "head_forward_score_mean": "forward head posture",
    "restlessness_score": "increased movement/restlessness",
    "notification_count": "notification volume",
    "phone_unlock_count": "phone check frequency",
    "heart_rate_delta_from_baseline": "heart rate deviation from your baseline",
    "heart_rate_variability": "heart rate variability",
    "meeting_within_15_minutes": "an upcoming meeting",
    "workload_duration_minutes": "workload duration",
}


def display_label(feature: str) -> str:
    return DISPLAY_LABELS.get(feature, feature.replace("_", " "))


def build_contributing_factors(contributions: list[dict[str, float | str]]) -> list[ContributingFactor]:
    factors = []
    for c in contributions:
        feature = str(c["feature"])
        factors.append(
            ContributingFactor(
                feature=feature,
                display_label=display_label(feature),
                direction=str(c["direction"]),
            )
        )
    return factors


def summary_sentence(factors: list[ContributingFactor]) -> str:
    if not factors:
        return "No dominant contributing signals identified for the current window."
    increasing = [f.display_label for f in factors if f.direction == "increases"][:3]
    if not increasing:
        return "Signals in the current window are broadly favorable."
    return "Primary contributing signals: " + ", ".join(increasing) + "."
