"""Five-day overview with strict personal/research provenance boundaries."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import pandas as pd

from app.core.paths import data_dir
from app.schemas.dashboard import CurrentState, WorkweekDay, WorkweekOverview, WorkweekSource

SWELL_RELATIVE_PATH = "raw/swell_kw/behavioral_features_per_minute.tab"
SWELL_FINGERPRINT = "8be9088b75b8e98f"


@lru_cache(maxsize=1)
def _load_research_reference() -> dict[str, dict[str, float]] | None:
    source_path = data_dir() / SWELL_RELATIVE_PATH
    if not source_path.exists():
        return None
    raw = pd.read_csv(source_path, sep="\t")
    required = {"Condition", "NasaTLX", "leanAngleavg", "HR"}
    if not required <= set(raw.columns):
        return None

    reference: dict[str, dict[str, float]] = {}
    for code, key in (("N", "neutral"), ("I", "interruption"), ("T", "time_pressure")):
        subset = raw.loc[raw["Condition"] == code]
        if subset.empty:
            continue
        workload = pd.to_numeric(subset["NasaTLX"], errors="coerce").mean()
        lean = pd.to_numeric(subset["leanAngleavg"], errors="coerce")
        posture = ((lean - 90).abs() / 35).clip(0, 1).mean() * 100
        heart_rate = pd.to_numeric(subset["HR"], errors="coerce").replace(999, pd.NA).mean()
        reference[key] = {
            "workload": float(workload),
            "posture": float(posture),
            "heart_rate": float(heart_rate),
        }
    return reference or None


def build_workweek(current: CurrentState, model_features: dict[str, float | bool], today: date | None = None) -> WorkweekOverview:
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    research = _load_research_reference()
    reference_sequence = (
        ("neutral", "Neutral-work reference"),
        ("interruption", "Interruption reference"),
        ("time_pressure", "Time-pressure reference"),
    )
    research_index = 0
    days: list[WorkweekDay] = []

    for offset in range(5):
        day = monday + timedelta(days=offset)
        label = day.strftime("%A")
        if day == today:
            posture = model_features.get("slouch_score_mean")
            heart_rate = model_features.get("heart_rate_mean")
            days.append(
                WorkweekDay(
                    date=day.isoformat(),
                    day_label=label,
                    provenance="live",
                    status_label="Your live day",
                    source_label="Connected personal signals",
                    primary_label="Cognitive load",
                    primary_score=current.cognitive_load,
                    posture_score=float(posture) * 100 if isinstance(posture, (int, float)) else None,
                    heart_rate_mean=float(heart_rate) if isinstance(heart_rate, (int, float)) else None,
                )
            )
        elif day < today and research and research_index < len(reference_sequence):
            key, status = reference_sequence[research_index]
            research_index += 1
            values = research.get(key)
            if values:
                days.append(
                    WorkweekDay(
                        date=day.isoformat(),
                        day_label=label,
                        provenance="research",
                        status_label=status,
                        source_label="SWELL-KW research benchmark — not your history",
                        primary_label="Workload reference",
                        primary_score=values["workload"],
                        posture_score=values["posture"],
                        heart_rate_mean=values["heart_rate"],
                    )
                )
                continue
            days.append(_pending_day(day, label, "Reference unavailable"))
        else:
            status = "Ready to learn" if day > today else "Personal data not yet collected"
            days.append(_pending_day(day, label, status))

    source = None
    if research:
        source = WorkweekSource(
            title="SWELL Knowledge Work Dataset",
            doi="10.17026/DANS-X55-69ZP",
            version="4.1",
            license="CC BY-NC-SA 4.0 — research prototype only",
            dataset_fingerprint=SWELL_FINGERPRINT,
            disclaimer="Reference values summarize controlled research conditions and are never presented as personal observations.",
        )

    return WorkweekOverview(
        week_start=monday.isoformat(),
        week_end=(monday + timedelta(days=4)).isoformat(),
        days=days,
        research_source=source,
        disclaimer=(
            "Only the day marked Live is your current personal signal. Research cards are benchmark context; "
            "future or uncollected days remain pending and will be replaced by your own observations over time."
        ),
    )


def _pending_day(day: date, label: str, status: str) -> WorkweekDay:
    return WorkweekDay(
        date=day.isoformat(),
        day_label=label,
        provenance="pending",
        status_label=status,
        source_label="No personal observation",
        primary_label="Awaiting signal",
    )
