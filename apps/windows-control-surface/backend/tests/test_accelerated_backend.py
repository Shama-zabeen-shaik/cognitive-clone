from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from app.inference.accelerated_backend import MultiTargetOnnxBackend
from app.inference.qnn_cli_session import QnnNetRunSession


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


def test_qnn_cli_session_writes_inputs_and_reads_probabilities(tmp_path: Path, monkeypatch):
    paths = {
        name: tmp_path / name
        for name in ("qnn-net-run.exe", "QnnHtp.dll", "model.bin")
    }
    for path in paths.values():
        path.write_bytes(b"test")

    def fake_run(command, **kwargs):
        assert "--retrieve_context" in command
        assert "--use_native_input_files" in command
        input_list = Path(command[command.index("--input_list") + 1]).read_text(encoding="utf-8")
        assert "features:=" in input_list
        assert "missing_mask:=" in input_list
        output_dir = Path(command[command.index("--output_dir") + 1]) / "Result_0"
        output_dir.mkdir(parents=True)
        np.asarray([0.1, 0.2, 0.3], dtype=np.float32).tofile(output_dir / "probabilities.raw")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    session = QnnNetRunSession(
        runner_path=paths["qnn-net-run.exe"],
        backend_path=paths["QnnHtp.dll"],
        context_binary_path=paths["model.bin"],
        output_count=3,
    )

    output = session.run(
        None,
        {
            "features": np.asarray([[1.0, 2.0]], dtype=np.float32),
            "missing_mask": np.asarray([[0.0, 1.0]], dtype=np.float32),
        },
    )[0]

    assert output.shape == (1, 3)
    assert output.tolist()[0] == pytest.approx([0.1, 0.2, 0.3])
