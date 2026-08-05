"""Regenerate docs/data-dictionary.md from configs/feature_schema.v1.yaml —
the schema YAML is the single source of truth; this script keeps the
human-readable doc from drifting out of sync with it.

Run from apps/windows-control-surface/backend/ with the backend venv active:
    .venv/Scripts/python.exe scripts/generate_data_dictionary.py
"""

from __future__ import annotations

from app.core.paths import repo_root
from app.schemas.feature_schema import load_feature_schema

ROLE_LABEL = {
    "identifier": "Identifier",
    "input": "Input",
    "label": "Label",
    "metadata": "Metadata",
}


def _range(f) -> str:
    if f.allowed_values is not None:
        return ", ".join(str(v) for v in f.allowed_values)
    if f.min is not None or f.max is not None:
        return f"[{f.min if f.min is not None else '-'}, {f.max if f.max is not None else '-'}]"
    return "—"


def main() -> None:
    schema = load_feature_schema()
    lines = [
        "# Data Dictionary",
        "",
        f"Canonical feature schema version `{schema.version}`. Generated from "
        "`apps/windows-control-surface/backend/configs/feature_schema.v1.yaml` by "
        "`apps/windows-control-surface/backend/scripts/generate_data_dictionary.py` — "
        "edit the YAML, not this file.",
        "",
        "| Field | Group | Type | Unit | Range / values | Role | Availability | Description |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for f in schema.fields:
        lines.append(
            f"| `{f.name}` | {f.group} | {f.dtype} | {f.unit or '—'} | {_range(f)} | "
            f"{ROLE_LABEL[f.role]} | {f.availability} | {f.description} |"
        )

    lines += [
        "",
        "## Feature groups excluded from default training",
        "",
        f"`{', '.join(schema.default_training_exclude_groups)}` — these are downstream "
        "intervention-outcome fields, not leading indicators; see "
        "`feature_schema.v1.yaml` for the rationale.",
        "",
    ]

    out_path = repo_root() / "docs" / "data-dictionary.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(schema.fields)} fields).")


if __name__ == "__main__":
    main()
