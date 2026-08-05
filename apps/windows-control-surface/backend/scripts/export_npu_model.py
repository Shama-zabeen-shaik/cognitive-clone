"""Export and fidelity-check Seventh Sense's multi-target NPU candidate."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import onnxruntime as ort
import pandas as pd

from app.core.paths import sample_data_path, scoring_engine_dir
from app.inference.npu_export import NpuTargetModel, build_multi_target_onnx, prepare_inputs
from app.models import registry
from app.schemas.models import TargetName
from app.storage.db import session_scope

TARGET_ORDER = [
    TargetName.overload_binary.value,
    TargetName.fatigue_binary.value,
    TargetName.focus_decline_binary.value,
]


def select_models() -> list[NpuTargetModel]:
    selected: list[NpuTargetModel] = []
    with session_scope() as session:
        for target in TARGET_ORDER:
            active = registry.get_active_model(session, target)
            if active is None:
                raise RuntimeError(f"No active model registered for {target}")
            candidate = active
            substituted = None
            if active.algorithm != "logistic_regression":
                compatible = [
                    model
                    for model in registry.list_models(session, target)
                    if model.run_id == active.run_id and model.algorithm == "logistic_regression"
                ]
                if not compatible:
                    raise RuntimeError(
                        f"{target}: active {active.algorithm} model has no logistic candidate in run {active.run_id}"
                    )
                candidate = compatible[0]
                substituted = active.model_id
            selected.append(
                NpuTargetModel(
                    target=target,
                    model_id=candidate.model_id,
                    run_id=candidate.run_id,
                    algorithm=candidate.algorithm,
                    artifact_path=candidate.artifact_path,
                    model=joblib.load(candidate.artifact_path),
                    substitutes_active_model_id=substituted,
                )
            )
    return selected


def validation_frame(feature_names: list[str], seed: int = 20260805) -> pd.DataFrame:
    base = pd.read_csv(sample_data_path())[feature_names].astype(float)
    rng = np.random.default_rng(seed)
    sampled = base.iloc[rng.integers(0, len(base), size=4096)].reset_index(drop=True)
    missing_rate = rng.uniform(0.0, 0.65, size=(len(sampled), 1))
    return sampled.mask(rng.random(sampled.shape) < missing_rate)


def fidelity_metrics(models: list[NpuTargetModel], model_path: Path, frame: pd.DataFrame) -> dict:
    feature_names = list(models[0].model.feature_names_in_)
    values, missing_mask = prepare_inputs(frame, feature_names)
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    input_shape = session.get_inputs()[0].shape
    fixed_batch = input_shape[0] if isinstance(input_shape[0], int) else None
    if fixed_batch is None:
        actual = session.run(None, {"features": values, "missing_mask": missing_mask})[0]
    else:
        if fixed_batch != 1:
            raise RuntimeError(f"Fidelity runner only supports fixed batch 1, got {fixed_batch}")
        actual = np.concatenate(
            [
                session.run(
                    None,
                    {"features": values[index : index + 1], "missing_mask": missing_mask[index : index + 1]},
                )[0]
                for index in range(len(values))
            ],
            axis=0,
        )
    expected = np.column_stack([model.model.predict_proba(frame)[:, 1] for model in models])
    error = np.abs(expected - actual)
    result = {}
    for index, target in enumerate(TARGET_ORDER):
        target_error = error[:, index]
        result[target] = {
            "mae": float(target_error.mean()),
            "p95": float(np.quantile(target_error, 0.95)),
            "p99": float(np.quantile(target_error, 0.99)),
            "max_abs": float(target_error.max()),
        }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=scoring_engine_dir() / "deployment" / "npu")
    parser.add_argument("--max-abs-error", type=float, default=1e-4)
    args = parser.parse_args()

    models = select_models()
    feature_names = list(models[0].model.feature_names_in_)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model_path = args.output_dir / "seventh_sense_multi_target.onnx"
    digest = build_multi_target_onnx(models, feature_names, model_path, batch_size=1)
    fidelity = fidelity_metrics(models, model_path, validation_frame(feature_names))
    worst = max(metrics["max_abs"] for metrics in fidelity.values())
    if worst > args.max_abs_error:
        raise RuntimeError(f"ONNX fidelity gate failed: max_abs={worst:.8f} > {args.max_abs_error:.8f}")

    manifest = {
        "schema_version": "1.0",
        "created_at": datetime.now(UTC).isoformat(),
        "model_path": model_path.name,
        "model_sha256": digest,
        "opset": 17,
        "feature_names": feature_names,
        "inputs": {"features": "float32[1,34] finite values", "missing_mask": "float32[1,34] 0/1"},
        "output": {"probabilities": TARGET_ORDER},
        "source_models": [
            {
                "target": model.target,
                "model_id": model.model_id,
                "run_id": model.run_id,
                "algorithm": model.algorithm,
                "substitutes_active_model_id": model.substitutes_active_model_id,
            }
            for model in models
        ],
        "fidelity": fidelity,
        "fidelity_gate": {"max_abs_error": args.max_abs_error, "passed": True},
        "runtime_evidence": {
            "cpu_onnxruntime": "verified",
            "qnn_hexagon": "not_yet_profiled_on_local_snapdragon",
        },
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"model": str(model_path), "manifest": str(manifest_path), "fidelity": fidelity}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
