import pandas as pd

from app.data.validation import validate_dataset


def test_valid_synthetic_dataset_passes(schema, synthetic_df):
    report = validate_dataset(synthetic_df, schema)
    assert report.passed
    assert report.feature_availability["participant_id"] == 1.0


def test_duplicate_windows_flagged(schema, synthetic_df):
    df = pd.concat([synthetic_df, synthetic_df.iloc[[0]]], ignore_index=True)
    report = validate_dataset(df, schema)
    assert not report.passed
    assert any(i.check == "duplicate_windows" for i in report.issues)


def test_impossible_range_flagged(schema, synthetic_df):
    df = synthetic_df.copy()
    df.loc[df.index[0], "idle_ratio"] = 5.0  # out of [0, 1]
    report = validate_dataset(df, schema)
    assert not report.passed
    assert any(i.check == "impossible_ranges" and i.field == "idle_ratio" for i in report.issues)


def test_target_leakage_flagged(schema, synthetic_df):
    df = synthetic_df.copy()
    df["typing_rate"] = df["overload_label"]
    report = validate_dataset(df, schema)
    assert any(i.check == "target_leakage" for i in report.issues)


def test_participant_leakage_risk_flagged(schema, synthetic_df):
    df = synthetic_df.copy()
    other_participant = [p for p in df["participant_id"].unique() if p != df["participant_id"].iloc[0]][0]
    df.loc[df.index[0], "participant_id"] = other_participant
    report = validate_dataset(df, schema)
    assert any(i.check == "participant_leakage_risk" for i in report.issues)


def test_missing_required_identifier_flagged(schema, synthetic_df):
    df = synthetic_df.drop(columns=["session_id"])
    report = validate_dataset(df, schema)
    assert not report.passed
    assert any(i.check == "required_identifiers" for i in report.issues)
