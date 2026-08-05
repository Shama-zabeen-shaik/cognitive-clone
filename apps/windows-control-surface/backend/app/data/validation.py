"""Dataset validation.

Produces both a machine-readable report (ValidationReport.to_dict()) and a
human-readable summary (ValidationReport.human_summary()), per
POST /api/v1/datasets/validate and `python -m app.cli validate-data`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

from app.schemas.feature_schema import FeatureSchema

Severity = Literal["error", "warning", "info"]

HIGH_CARDINALITY_RATIO_THRESHOLD = 0.9
CONSTANT_COLUMN_MIN_ROWS = 5


@dataclass
class ValidationIssue:
    severity: Severity
    check: str
    message: str
    field: str | None = None

    def to_dict(self) -> dict:
        return {
            "severity": self.severity,
            "check": self.check,
            "message": self.message,
            "field": self.field,
        }


@dataclass
class ValidationReport:
    row_count: int
    issues: list[ValidationIssue] = field(default_factory=list)
    feature_availability: dict[str, float] = field(default_factory=dict)
    label_availability: dict[str, float] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)

    def to_dict(self) -> dict:
        return {
            "row_count": self.row_count,
            "passed": self.passed,
            "issues": [i.to_dict() for i in self.issues],
            "feature_availability": self.feature_availability,
            "label_availability": self.label_availability,
        }

    def human_summary(self) -> str:
        lines = [f"Validation {'PASSED' if self.passed else 'FAILED'} — {self.row_count} rows."]
        errors = [i for i in self.issues if i.severity == "error"]
        warnings = [i for i in self.issues if i.severity == "warning"]
        if errors:
            lines.append(f"\n{len(errors)} error(s):")
            lines.extend(f"  - [{i.check}] {i.message}" for i in errors)
        if warnings:
            lines.append(f"\n{len(warnings)} warning(s):")
            lines.extend(f"  - [{i.check}] {i.message}" for i in warnings)
        if not errors and not warnings:
            lines.append("No issues found.")
        return "\n".join(lines)


def validate_dataset(df: pd.DataFrame, schema: FeatureSchema) -> ValidationReport:
    issues: list[ValidationIssue] = []
    report = ValidationReport(row_count=len(df))

    # 1. Required identifiers present and non-null.
    for f in schema.identifiers():
        if f.name not in df.columns:
            issues.append(
                ValidationIssue("error", "required_identifiers", f"Missing identifier column '{f.name}'.", f.name)
            )
        elif df[f.name].isna().any():
            n_missing = int(df[f.name].isna().sum())
            issues.append(
                ValidationIssue(
                    "error",
                    "required_identifiers",
                    f"{n_missing} row(s) have a null '{f.name}'.",
                    f.name,
                )
            )

    has_ids = {"participant_id", "session_id", "window_start"} <= set(df.columns)

    # 2. Duplicate windows.
    if has_ids:
        dupes = df.duplicated(subset=["participant_id", "session_id", "window_start"]).sum()
        if dupes:
            issues.append(
                ValidationIssue(
                    "error", "duplicate_windows", f"{int(dupes)} duplicate (participant, session, window_start) row(s)."
                )
            )

    # 3. Invalid timestamps.
    if {"window_start", "window_end"} <= set(df.columns):
        starts = pd.to_datetime(df["window_start"], utc=True, errors="coerce")
        ends = pd.to_datetime(df["window_end"], utc=True, errors="coerce")
        n_unparsable = int(starts.isna().sum() + ends.isna().sum())
        if n_unparsable:
            issues.append(
                ValidationIssue("error", "invalid_timestamps", f"{n_unparsable} unparsable timestamp value(s).")
            )
        bad_order = int(((ends < starts) & starts.notna() & ends.notna()).sum())
        if bad_order:
            issues.append(
                ValidationIssue(
                    "error", "invalid_timestamps", f"{bad_order} row(s) have window_end before window_start."
                )
            )

    # 4. Impossible ranges.
    for f in schema.fields:
        if f.name not in df.columns or f.min is None and f.max is None:
            continue
        series = pd.to_numeric(df[f.name], errors="coerce")
        oob = series.notna() & (
            (series < f.min if f.min is not None else False)
            | (series > f.max if f.max is not None else False)
        )
        if oob.any():
            issues.append(
                ValidationIssue(
                    "error",
                    "impossible_ranges",
                    f"{int(oob.sum())} value(s) of '{f.name}' fall outside documented range [{f.min}, {f.max}].",
                    f.name,
                )
            )

    # 5. Label availability.
    for f in schema.labels():
        if f.name in df.columns:
            avail = float(df[f.name].notna().mean()) if len(df) else 0.0
            report.label_availability[f.name] = avail
            if avail == 0:
                issues.append(
                    ValidationIssue(
                        "warning",
                        "label_availability",
                        f"Label '{f.name}' has no non-null values in this dataset.",
                        f.name,
                    )
                )
        else:
            report.label_availability[f.name] = 0.0
            issues.append(
                ValidationIssue(
                    "warning", "label_availability", f"Label '{f.name}' is not present in this dataset.", f.name
                )
            )

    # 6. Participant leakage risk — a session_id must belong to exactly one participant.
    if has_ids:
        session_owner_counts = df.groupby("session_id")["participant_id"].nunique()
        leaky_sessions = session_owner_counts[session_owner_counts > 1]
        if len(leaky_sessions):
            issues.append(
                ValidationIssue(
                    "error",
                    "participant_leakage_risk",
                    f"{len(leaky_sessions)} session_id(s) are shared across multiple participant_id(s): "
                    f"{list(leaky_sessions.index[:5])}...",
                )
            )

    # 7. Missingness by feature.
    for f in schema.fields:
        if f.name in df.columns and len(df):
            report.feature_availability[f.name] = float(df[f.name].notna().mean())
        else:
            report.feature_availability[f.name] = 0.0
        if f.role == "input" and f.availability == "required" and report.feature_availability.get(f.name, 0) < 0.5:
            issues.append(
                ValidationIssue(
                    "warning",
                    "missingness_by_feature",
                    f"Required input '{f.name}' is missing in more than half of rows "
                    f"({report.feature_availability[f.name]:.0%} available).",
                    f.name,
                )
            )

    # 8. Constant columns.
    if len(df) >= CONSTANT_COLUMN_MIN_ROWS:
        for f in schema.inputs():
            if f.name not in df.columns:
                continue
            nunique = df[f.name].nunique(dropna=True)
            if nunique <= 1 and df[f.name].notna().any():
                issues.append(
                    ValidationIssue(
                        "warning",
                        "constant_columns",
                        f"Input '{f.name}' has a single constant value across all rows.",
                        f.name,
                    )
                )

    # 9. High-cardinality string columns.
    for f in schema.fields:
        if f.dtype == "string" and f.role != "identifier" and f.name in df.columns and len(df):
            ratio = df[f.name].nunique(dropna=True) / len(df)
            if ratio > HIGH_CARDINALITY_RATIO_THRESHOLD:
                issues.append(
                    ValidationIssue(
                        "warning",
                        "high_cardinality_string_columns",
                        f"'{f.name}' has {ratio:.0%} unique values relative to row count; "
                        "unlikely to generalize as a feature.",
                        f.name,
                    )
                )

    # 10. Target leakage — an input column identical to a label column.
    for label in schema.labels():
        if label.name not in df.columns:
            continue
        for inp in schema.inputs():
            if inp.name not in df.columns:
                continue
            try:
                if df[label.name].notna().sum() > 0 and df[inp.name].equals(df[label.name]):
                    issues.append(
                        ValidationIssue(
                            "error",
                            "target_leakage",
                            f"Input '{inp.name}' is identical to label '{label.name}' — "
                            "remove it from training features.",
                            inp.name,
                        )
                    )
            except (TypeError, ValueError):
                continue

    # 11. Unsupported columns.
    known = {f.name for f in schema.fields}
    for col in df.columns:
        if col not in known:
            issues.append(
                ValidationIssue(
                    "info",
                    "unsupported_columns",
                    f"Column '{col}' is not part of the canonical schema and will be ignored.",
                )
            )

    report.issues = issues
    return report


def validate_split_participant_overlap(
    train_participant_ids: set[str], test_participant_ids: set[str]
) -> list[ValidationIssue]:
    overlap = train_participant_ids & test_participant_ids
    if not overlap:
        return []
    return [
        ValidationIssue(
            "error",
            "train_test_participant_overlap",
            f"{len(overlap)} participant(s) appear in both train and test splits: {sorted(overlap)[:10]}...",
        )
    ]
