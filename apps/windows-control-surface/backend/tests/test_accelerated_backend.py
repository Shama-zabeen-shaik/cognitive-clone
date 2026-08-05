from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app.inference.accelerated_backend import MultiTargetOnnxBackend


class FakeSession:
    def run(self, _outputs, inputs):
        assert inputs["features"].shape == (1, 2)
        assert inputs["missing_mask"].tolist() == [[0.0, 1.0]]
        return [np.asarray([[0.2, 0.3, 0.4]], dtype=np.float32)]


def _manifest(tmp_path: Path) -> tuple[Path, dict]:
    data = {
        "feature_names": ["present", "missing"],
        "output": {"probabilities": ["overload_binary", "fatigue_binary", "focus_decline_binary"]},
        "source_models": [
            {"target": "overload_binary", "model_id": "m-a"},
            {"target": "fatigue_binary", "model_id": "m-b"},
            {"target": "focus_decline_binary", "model_id": "m-c"},
        ],
        "model_sha256": "abc",
        "fidelity_gate": {"passed": True},
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path, data


def test_multi_target_backend_prepares_missing_mask_and_maps_outputs(tmp_path: Path):
    path, manifest = _manifest(tmp_path)
    backend = MultiTargetOnnxBackend(
        requested_mode="qnn",
        manifest_path=path,
        session=FakeSession(),
        execution_provider="QNNExecutionProvider",
        available_execution_providers=["QNNExecutionProvider", "CPUExecutionProvider"],
        manifest=manifest,
    )

    prediction = backend.timed_predict({"present": 1.5, "missing": float("nan")})

    assert prediction == {
        "overload_binary": np.float32(0.2),
        "fatigue_binary": np.float32(0.3),
        "focus_decline_binary": np.float32(0.4),
    }
    assert backend.functional
    assert backend.status()["name"] == "qualcomm_qnn_multi_target"


def test_backend_requires_exact_active_model_match(tmp_path: Path):
    path, manifest = _manifest(tmp_path)
    backend = MultiTargetOnnxBackend(
        requested_mode="onnx_cpu",
        manifest_path=path,
        session=FakeSession(),
        execution_provider="CPUExecutionProvider",
        manifest=manifest,
    )

    assert backend.compatible_with(
        {"overload_binary": "m-a", "fatigue_binary": "m-b", "focus_decline_binary": "m-c"}
    )
    assert not backend.compatible_with(
        {"overload_binary": "m-a", "fatigue_binary": "different", "focus_decline_binary": "m-c"}
    )


def test_nonfunctional_backend_reports_fallback_reason(tmp_path: Path):
    path, _ = _manifest(tmp_path)
    backend = MultiTargetOnnxBackend(
        requested_mode="auto",
        manifest_path=path,
        reason="QNNExecutionProvider is unavailable",
    )

    status = backend.status()
    assert not status["functional"]
    assert status["reason"] == "QNNExecutionProvider is unavailable"

