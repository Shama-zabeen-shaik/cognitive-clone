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
