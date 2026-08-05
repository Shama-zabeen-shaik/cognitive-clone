"""Regenerate the committed synthetic sample dataset at
data/sample/demo_cognitive_state.csv.

Run from apps/windows-control-surface/backend/ with the backend venv active:
    .venv/Scripts/python.exe scripts/generate_sample_data.py
"""

from __future__ import annotations

from app.core.paths import sample_data_path
from app.data.synthetic_generator import generate_canonical_dataframe


def main() -> None:
    df = generate_canonical_dataframe(n_participants=8, sessions_per_participant=2, seed=42)
    out_path = sample_data_path()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"Wrote {len(df)} rows ({df.participant_id.nunique()} participants) to {out_path}")
    print(f"overload_label rate: {df.overload_label.mean():.3f}")
    print(f"fatigue_label rate: {df.fatigue_label.mean():.3f}")
    print(f"focus_decline_label rate: {df.focus_decline_label.mean():.3f}")


if __name__ == "__main__":
    main()
