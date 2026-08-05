from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.inference.npu_export import NpuTargetModel, build_multi_target_onnx, prepare_inputs

onnxruntime = pytest.importorskip("onnxruntime")
pytest.importorskip("onnx")


def _fit_model(frame: pd.DataFrame, labels: np.ndarray, model_id: str, target: str) -> NpuTargetModel:
    estimator = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("estimator", LogisticRegression(max_iter=500, random_state=42)),
        ]
    )
    calibrated = CalibratedClassifierCV(estimator, method="isotonic", cv=3)
    calibrated.fit(frame, labels)
    return NpuTargetModel(
        target=target,
        model_id=model_id,
        run_id="test-run",
        algorithm="logistic_regression",
        artifact_path="unused.joblib",
        model=calibrated,
    )


def test_qnn_friendly_onnx_matches_calibrated_models_with_missing_values(tmp_path: Path):
    rng = np.random.default_rng(42)
    features = ["a", "b", "c", "d"]
    values = rng.normal(size=(600, len(features)))
    frame = pd.DataFrame(values, columns=features)
    models = [
        _fit_model(frame, (values[:, 0] + values[:, 1] > 0).astype(int), "m-a", "overload_binary"),
        _fit_model(frame, (values[:, 2] - values[:, 3] > 0.2).astype(int), "m-b", "fatigue_binary"),
        _fit_model(frame, (values.sum(axis=1) > -0.4).astype(int), "m-c", "focus_decline_binary"),
    ]
    validation = frame.iloc[:180].copy()
    validation.loc[validation.index[::3], "a"] = np.nan
    validation.loc[validation.index[::4], "c"] = np.nan
    model_path = tmp_path / "multi-target.onnx"

    digest = build_multi_target_onnx(models, features, model_path, batch_size=1)
    finite_values, missing_mask = prepare_inputs(validation, features)
    session = onnxruntime.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    actual = np.concatenate(
        [
            session.run(
                None,
                {
                    "features": finite_values[index : index + 1],
                    "missing_mask": missing_mask[index : index + 1],
                },
            )[0]
            for index in range(len(validation))
        ],
        axis=0,
    )
    expected = np.column_stack([model.model.predict_proba(validation)[:, 1] for model in models])

    assert len(digest) == 64
    assert session.get_inputs()[0].shape == [1, len(features)]
    assert actual.shape == (len(validation), 3)
    np.testing.assert_allclose(actual, expected, rtol=1e-4, atol=1e-4)


def test_export_rejects_non_logistic_estimator(tmp_path: Path):
    from sklearn.ensemble import RandomForestClassifier

    rng = np.random.default_rng(7)
    frame = pd.DataFrame(rng.normal(size=(90, 2)), columns=["a", "b"])
    labels = (frame["a"] > 0).astype(int)
    estimator = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("estimator", RandomForestClassifier(n_estimators=5, random_state=7)),
        ]
    )
    calibrated = CalibratedClassifierCV(estimator, method="isotonic", cv=3).fit(frame, labels)
    model = NpuTargetModel("overload_binary", "m-rf", "run", "random_forest", "unused", calibrated)

    with pytest.raises(ValueError, match="not QNN-compatible"):
        build_multi_target_onnx([model], ["a", "b"], tmp_path / "bad.onnx")
