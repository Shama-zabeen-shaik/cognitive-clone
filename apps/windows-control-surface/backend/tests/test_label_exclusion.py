from app.models.training import prepare_xy


def test_prepare_xy_excludes_all_label_columns(schema, synthetic_df):
    prepared = prepare_xy(synthetic_df, schema, label_column="overload_label")
    assert "overload_label" not in prepared.feature_names
    assert "fatigue_label" not in prepared.feature_names
    assert "focus_decline_label" not in prepared.feature_names
    assert "participant_id" not in prepared.feature_names


def test_prepare_xy_drops_unlabeled_rows(schema, synthetic_df):
    df = synthetic_df.copy()
    df.loc[df.index[:5], "overload_label"] = None
    prepared = prepare_xy(df, schema, label_column="overload_label")
    assert len(prepared.X) == len(df) - 5
