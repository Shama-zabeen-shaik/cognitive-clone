"""Deterministic synthetic canonical dataset generator.

Shared by DemoSyntheticAdapter (on-demand generation) and
scripts/generate_sample_data.py (which produces the committed
data/sample/demo_cognitive_state.csv). Explicitly synthetic — see
docs/privacy-and-limitations.md. Generates noisy, imperfectly-separated,
imbalanced, participant-varying data on purpose (see CLAUDE execution rules):
this is a demonstration dataset, not a claim about real cognitive state.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd

SCHEMA_VERSION = "1.0.0"


@dataclass
class ParticipantPersona:
    participant_id: str
    baseline_typing_rate: float
    baseline_idle_ratio: float
    volatility: float
    has_watch: bool
    has_phone: bool
    has_vision: bool
    has_arduino: bool


def _make_personas(n_participants: int, rng: np.random.Generator) -> list[ParticipantPersona]:
    personas = []
    for i in range(n_participants):
        pid = f"p{i + 1:03d}"
        personas.append(
            ParticipantPersona(
                participant_id=pid,
                baseline_typing_rate=float(rng.uniform(120, 260)),
                baseline_idle_ratio=float(rng.uniform(0.05, 0.25)),
                volatility=float(rng.uniform(0.6, 1.6)),
                # Not every participant has every device — exercises the
                # feature-availability report and imputation path.
                has_watch=bool(rng.random() < 0.6),
                has_phone=bool(rng.random() < 0.85),
                has_vision=bool(rng.random() < 0.7),
                has_arduino=bool(rng.random() < 0.8),
            )
        )
    return personas


def _latent_overload_trajectory(n_windows: int, rng: np.random.Generator, volatility: float) -> np.ndarray:
    """A bounded random walk in [0, 1] representing an unobserved cognitive
    load level, driving correlated feature generation and labels. Never
    written out — only its noisy downstream effects are."""
    steps = rng.normal(0, 0.06 * volatility, size=n_windows)
    walk = np.clip(np.cumsum(steps) + rng.uniform(0.15, 0.35), 0, 1)
    # occasional overload episodes (rises then decays)
    n_episodes = rng.integers(0, 3)
    for _ in range(n_episodes):
        center = rng.integers(0, n_windows)
        width = rng.integers(5, max(6, n_windows // 4))
        idx = np.arange(n_windows)
        bump = np.exp(-((idx - center) ** 2) / (2 * width**2)) * rng.uniform(0.3, 0.6)
        walk = np.clip(walk + bump, 0, 1)
    return walk


def generate_canonical_dataframe(
    n_participants: int = 10,
    sessions_per_participant: int = 2,
    session_minutes: tuple[int, int] = (30, 75),
    window_size_seconds: int = 60,
    stride_seconds: int = 30,
    missing_value_rate: float = 0.03,
    seed: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    personas = _make_personas(n_participants, rng)
    rows: list[dict] = []
    base_time = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)

    for persona in personas:
        for session_idx in range(sessions_per_participant):
            duration_min = int(rng.integers(*session_minutes))
            n_windows = max(1, (duration_min * 60 - window_size_seconds) // stride_seconds + 1)
            session_id = f"{persona.participant_id}-s{session_idx + 1}"
            session_start = base_time + timedelta(
                days=int(rng.integers(0, 10)), hours=int(rng.integers(0, 8))
            )
            latent = _latent_overload_trajectory(n_windows, rng, persona.volatility)
            latent_fatigue = np.clip(
                np.cumsum(rng.normal(0.0015, 0.015, size=n_windows)) + rng.uniform(0.02, 0.12), 0, 1
            )
            continuous_work = 0.0

            for w in range(n_windows):
                t_start = session_start + timedelta(seconds=w * stride_seconds)
                t_end = t_start + timedelta(seconds=window_size_seconds)
                load = latent[w]
                fatigue = latent_fatigue[w]
                continuous_work += window_size_seconds / 60.0

                row = {
                    "participant_id": persona.participant_id,
                    "session_id": session_id,
                    "window_start": t_start.isoformat(),
                    "window_end": t_end.isoformat(),
                    "source_mode": "simulated",
                    "schema_version": SCHEMA_VERSION,
                    # Laptop — always present, noisy, inversely/positively
                    # correlated with latent load as appropriate.
                    "typing_rate": max(
                        0, rng.normal(persona.baseline_typing_rate * (1 - 0.25 * load - 0.25 * fatigue), 15)
                    ),
                    "typing_error_rate": float(
                        np.clip(rng.normal(0.02 + 0.06 * load + 0.08 * fatigue, 0.02), 0, 1)
                    ),
                    "mouse_distance": max(0, rng.normal(3000 + 4000 * load - 1500 * fatigue, 800)),
                    "mouse_click_count": max(0, int(rng.normal(20 + 30 * load, 8))),
                    "idle_ratio": float(
                        np.clip(rng.normal(persona.baseline_idle_ratio + 0.35 * fatigue, 0.04), 0, 1)
                    ),
                    "application_switch_count": max(0, int(rng.normal(2 + 10 * load, 3))),
                    "context_switch_rate": max(0.0, rng.normal(1 + 6 * load, 1.5)),
                    "continuous_work_minutes": continuous_work,
                    "minutes_since_break": continuous_work,
                    # Context — always present.
                    "meeting_within_15_minutes": bool(rng.random() < (0.1 + 0.2 * load)),
                    "time_of_day_sin": float(np.sin(2 * np.pi * (t_end.hour * 60 + t_end.minute) / 1440)),
                    "time_of_day_cos": float(np.cos(2 * np.pi * (t_end.hour * 60 + t_end.minute) / 1440)),
                    "workload_duration_minutes": continuous_work,
                }

                if persona.has_phone:
                    row.update(
                        {
                            "phone_unlock_count": max(0, int(rng.normal(1 + 4 * load, 2))),
                            "phone_screen_minutes": max(0.0, rng.normal(0.5 + 2 * load, 0.8)),
                            "notification_count": max(0, int(rng.normal(1 + 5 * load, 2))),
                            "notification_interaction_count": max(0, int(rng.normal(0.5 + 2 * load, 1))),
                            "phone_motion_level": float(np.clip(rng.normal(0.1 + 0.2 * load, 0.1), 0, 1)),
                        }
                    )

                if persona.has_vision:
                    row.update(
                        {
                            "person_present_ratio": float(np.clip(rng.normal(0.9 - 0.3 * fatigue, 0.08), 0, 1)),
                            "slouch_score_mean": float(np.clip(rng.normal(0.15 + 0.55 * fatigue, 0.12), 0, 1)),
                            "head_forward_score_mean": float(
                                np.clip(rng.normal(0.15 + 0.45 * fatigue, 0.12), 0, 1)
                            ),
                            "posture_variability": float(np.clip(rng.normal(0.15 + 0.2 * load, 0.1), 0, 1)),
                            "restlessness_score": float(np.clip(rng.normal(0.1 + 0.35 * load, 0.15), 0, 1)),
                            "away_from_desk_ratio": float(np.clip(rng.normal(0.05 + 0.25 * fatigue, 0.06), 0, 1)),
                        }
                    )

                if persona.has_arduino:
                    screen_dist = max(10.0, rng.normal(55 - 15 * load, 10))
                    row.update(
                        {
                            "screen_distance_mean_cm": screen_dist,
                            "screen_distance_min_cm": max(5.0, screen_dist - abs(rng.normal(10, 5))),
                            "too_close_ratio": float(np.clip(rng.normal(0.1 + 0.3 * load, 0.15), 0, 1)),
                            "ambient_temperature_mean_c": float(rng.normal(22, 2)),
                            "knob_self_report": float(np.clip(rng.normal(load * 10, 2), 0, 10)),
                            "accepted_intervention": bool(rng.random() < 0.05),
                            "dismissed_intervention": bool(rng.random() < 0.03),
                            "helpful_feedback": bool(rng.random() < 0.04),
                        }
                    )

                if persona.has_watch:
                    hr_delta = rng.normal(8 * load, 4)
                    row.update(
                        {
                            "heart_rate_mean": float(np.clip(rng.normal(70 + 8 * load, 6), 45, 180)),
                            "heart_rate_delta_from_baseline": float(hr_delta),
                            "heart_rate_variability": float(
                                max(5.0, rng.normal(55 - 10 * load - 15 * fatigue, 8))
                            ),
                            "movement_level": float(np.clip(rng.normal(0.15 + 0.15 * load, 0.1), 0, 1)),
                            "wear_detected_ratio": float(np.clip(rng.normal(0.95, 0.05), 0, 1)),
                        }
                    )

                # Labels — probabilistic, not a deterministic threshold, so
                # classes are not perfectly separable from the latent signal.
                overload_p = float(np.clip(0.04 + 0.5 * load + rng.normal(0, 0.07), 0.01, 0.95))
                fatigue_p = float(np.clip(0.03 + 0.55 * fatigue + rng.normal(0, 0.07), 0.01, 0.95))
                focus_decline_p = float(
                    np.clip(0.03 + 0.35 * load + 0.2 * fatigue + rng.normal(0, 0.07), 0.01, 0.95)
                )
                row["overload_label"] = int(rng.random() < overload_p)
                row["fatigue_label"] = int(rng.random() < fatigue_p)
                row["focus_decline_label"] = int(rng.random() < focus_decline_p)

                rows.append(row)

    df = pd.DataFrame(rows)

    # Sprinkle additional missingness into optional numeric columns only —
    # never into identifiers or labels — to exercise imputation/validation.
    optional_numeric_cols = [
        c
        for c in df.columns
        if c
        not in (
            "participant_id",
            "session_id",
            "window_start",
            "window_end",
            "source_mode",
            "schema_version",
            "overload_label",
            "fatigue_label",
            "focus_decline_label",
        )
    ]
    mask = rng.random(size=(len(df), len(optional_numeric_cols))) < missing_value_rate
    for j, col in enumerate(optional_numeric_cols):
        if col not in df.columns:
            continue
        if df[col].dtype == bool:
            df[col] = df[col].astype(object)
        df.loc[mask[:, j], col] = np.nan

    return df
