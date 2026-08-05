import numpy as np

from app.models.registry import load_artifact, save_artifact
from app.models.training import load_training_config, train_one


def test_save_and_load_artifact_roundtrip(schema, synthetic_df, tmp_path, monkeypatch):
    monkeypatch.setattr("app.models.registry.artifacts_dir", lambda: tmp_path)
    config = load_training_config()
    result = train_one(
        synthetic_df,
        schema,
        target_name="overload_binary",
        label_column="overload_label",
        algorithm="logistic_regression",
        split_strategy="group_by_participant",
        training_config=config,
    )
    path = save_artifact("test-model", result.pipeline)
    loaded = load_artifact(path)

    row = synthetic_df[result.feature_names].iloc[[0]]
    original_pred = result.pipeline.predict_proba(row)
    loaded_pred = loaded.predict_proba(row)
    assert np.allclose(original_pred, loaded_pred)
