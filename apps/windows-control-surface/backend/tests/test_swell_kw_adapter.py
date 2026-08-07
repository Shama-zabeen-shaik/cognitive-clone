from pathlib import Path

import pandas as pd
import pytest

from app.data.adapters.base import DatasetAdapterError
from app.data.adapters.swell_kw import SwellKwAdapter


def _write_csv(df: pd.DataFrame, tmp_path: Path) -> str:
    path = tmp_path / "swell_sample.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_swell_adapter_maps_condition_to_overload_label(tmp_path, schema):
    raw = pd.DataFrame(
        {
            "PP": ["1", "1", "2", "2"],
            "Session": ["1a", "1a", "2a", "2a"],
            "DateTime": [
                "2026-01-01T09:00:00Z",
                "2026-01-01T09:01:00Z",
                "2026-01-01T09:00:00Z",
                "2026-01-01T09:01:00Z",
            ],
            "Condition": ["N", "T", "I", "N"],
            "NrKeystrokes": [100, 120, 90, 80],
        }
    )
    path = _write_csv(raw, tmp_path)
    result = SwellKwAdapter(schema).load(path)
    df = result.dataframe

    assert df["overload_label"].tolist() == [0, 1, 1, 0]
    assert df["typing_rate"].tolist() == [100, 120, 90, 80]
    assert df["participant_id"].tolist() == ["1", "1", "2", "2"]
    # fatigue/focus_decline have no SWELL-KW manipulation and must not be fabricated
    assert df["fatigue_label"].isna().all()
    assert df["focus_decline_label"].isna().all()


def test_swell_adapter_fails_loudly_on_missing_required_column(tmp_path, schema):
    raw = pd.DataFrame({"PP": ["1"], "DateTime": ["2026-01-01T09:00:00Z"], "Condition": ["N"]})
    path = _write_csv(raw, tmp_path)
    with pytest.raises(DatasetAdapterError, match="Session"):
        SwellKwAdapter(schema).load(path)


def test_swell_adapter_mapping_report_lists_unavailable_fields(tmp_path, schema):
    raw = pd.DataFrame(
        {
            "PP": ["1"],
            "Session": ["1a"],
            "DateTime": ["2026-01-01T09:00:00Z"],
            "Condition": ["N"],
        }
    )
    path = _write_csv(raw, tmp_path)
    result = SwellKwAdapter(schema).load(path)
    assert "phone_unlock_count" in result.mapping_report.unavailable_fields
    assert "heart_rate_mean" in result.mapping_report.unavailable_fields


def test_swell_adapter_supports_auditable_unit_transforms(tmp_path, schema):
    raw = pd.DataFrame(
        {
            "PP": ["1", "1"],
            "Blok": [1, 1],
            "timestamp": ["20260101T090000000", "20260101T090100000"],
            "Condition": ["N", "T"],
            "SnKeyStrokes": [100, 0],
            "SnErrorKeys": [5, 0],
            "leanAngleavg": [90.0, 107.5],
            "RMSSD": [0.05, 0.08],
        }
    )
    path = tmp_path / "swell_sample.tab"
    raw.to_csv(path, sep="\t", index=False)
    mapping = tmp_path / "mapping.yaml"
    mapping.write_text(
        """
read_csv: {sep: "\\t"}
required_columns: {participant_id: PP, session_id: Blok, timestamp: timestamp}
condition_column: Condition
condition_values: {neutral: N, time_pressure: T}
label_derivation:
  overload_label: {positive_conditions: [time_pressure], negative_conditions: [neutral]}
  fatigue_label: null
  focus_decline_label: null
feature_columns:
  typing_error_rate:
    {operation: ratio, numerator: SnErrorKeys, denominator: SnKeyStrokes, when_denominator_zero: 0, clip: [0, 1]}
  slouch_score_mean:
    {operation: source, source: leanAngleavg, absolute_deviation_from: 90, scale: 0.02857142857142857, clip: [0, 1]}
  heart_rate_variability: {operation: source, source: RMSSD, scale: 1000, clip: [0, 300]}
""",
        encoding="utf-8",
    )

    result = SwellKwAdapter(schema).load(str(path), mapping_config_path=str(mapping))

    assert result.dataframe["typing_error_rate"].tolist() == [0.05, 0.0]
    assert result.dataframe["slouch_score_mean"].tolist() == pytest.approx([0.0, 0.5])
    assert result.dataframe["heart_rate_variability"].tolist() == [50.0, 80.0]
