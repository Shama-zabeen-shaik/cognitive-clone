"""Provider-aware multi-target ONNX/QNN inference with honest fallback.

The accelerated backend is opt-in and never silently labels CPU execution as
NPU execution. ``auto`` selects QNN only when ONNX Runtime exposes the QNN EP
and session creation succeeds. ``qnn_cli`` is an explicit transitional bridge
to the native ARM64 runner. Otherwise the existing sklearn backend remains
active and the diagnostic status records the exact reason.
"""

from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import numpy as np

from app.core.paths import scoring_engine_dir
from app.inference.qnn_cli_session import QnnNetRunSession


@dataclass
class MultiTargetLatencyStats:
    latencies_ms: list[float] = field(default_factory=list)

    def record(self, latency_ms: float) -> None:
        self.latencies_ms.append(latency_ms)
        if len(self.latencies_ms) > 500:
            self.latencies_ms = self.latencies_ms[-500:]

    def summary(self) -> dict:
        if not self.latencies_ms:
            return {"last_ms": None, "mean_ms": None, "p50_ms": None, "p95_ms": None, "p99_ms": None}
        values = np.asarray(self.latencies_ms, dtype=np.float64)
        return {
            "last_ms": float(values[-1]),
            "mean_ms": float(values.mean()),
            "p50_ms": float(np.quantile(values, 0.50)),
            "p95_ms": float(np.quantile(values, 0.95)),
            "p99_ms": float(np.quantile(values, 0.99)),
        }


class MultiTargetOnnxBackend:
    def __init__(
        self,
        *,
        requested_mode: str,
        manifest_path: Path,
        session=None,
        execution_provider: str | None = None,
        available_execution_providers: list[str] | None = None,
        reason: str | None = None,
        manifest: dict | None = None,
    ) -> None:
        self.requested_mode = requested_mode
        self.manifest_path = manifest_path
        self.session = session
        self.execution_provider = execution_provider
        self.available_execution_providers = available_execution_providers or []
        self.reason = reason
        self.manifest = manifest or {}
        self.latency_stats = MultiTargetLatencyStats()

    @property
    def functional(self) -> bool:
        return self.session is not None

    @property
    def name(self) -> str:
        if self.execution_provider == "QNNExecutionProvider":
            return "qualcomm_qnn_multi_target"
        if self.execution_provider == QnnNetRunSession.provider_name:
            return "qualcomm_qnn_hexagon_cli_bridge"
        if self.execution_provider == "CPUExecutionProvider":
            return "onnxruntime_cpu_multi_target"
        return "accelerated_multi_target"

    @classmethod
    def from_environment(cls) -> MultiTargetOnnxBackend:
        mode = os.getenv("SEVENTH_SENSE_ACCELERATOR", "auto").strip().lower()
        manifest_path = Path(
            os.getenv(
                "SEVENTH_SENSE_NPU_MANIFEST",
                str(scoring_engine_dir() / "deployment" / "npu" / "manifest.json"),
            )
        )
        if mode in {"off", "disabled", "sklearn_cpu"}:
            return cls(requested_mode=mode, manifest_path=manifest_path, reason="accelerator disabled by configuration")
        if mode not in {"auto", "qnn", "qnn_cli", "onnx_cpu"}:
            return cls(requested_mode=mode, manifest_path=manifest_path, reason=f"unsupported accelerator mode: {mode}")
        if not manifest_path.exists():
            return cls(requested_mode=mode, manifest_path=manifest_path, reason="NPU manifest not found")

        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            model_path = Path(manifest["model_path"])
            if not model_path.is_absolute():
                model_path = manifest_path.parent / model_path
            if not manifest.get("fidelity_gate", {}).get("passed"):
                raise ValueError("artifact fidelity gate is not marked passed")
            if not model_path.exists():
                raise FileNotFoundError(f"model artifact not found: {model_path}")
            actual_hash = sha256(model_path.read_bytes()).hexdigest()
            if actual_hash != manifest.get("model_sha256"):
                raise ValueError("model SHA-256 does not match manifest")

            if mode == "qnn_cli":
                qnn_manifest_path = Path(
                    os.getenv(
                        "SEVENTH_SENSE_QNN_MANIFEST",
                        str(scoring_engine_dir() / "deployment" / "qnn" / "manifest.json"),
                    )
                )
                qnn_manifest = json.loads(qnn_manifest_path.read_text(encoding="utf-8"))
                if not qnn_manifest.get("accuracy", {}).get("gate", {}).get("passed"):
                    raise ValueError("QNN hardware accuracy gate is not marked passed")
                context_info = qnn_manifest["artifacts"]["context_binary"]
                context_path = qnn_manifest_path.parent / context_info["path"]
                if sha256(context_path.read_bytes()).hexdigest() != context_info["sha256"]:
                    raise ValueError("QNN context binary SHA-256 does not match manifest")

                qairt_root_value = os.getenv("SEVENTH_SENSE_QAIRT_ROOT") or os.getenv("QNN_SDK_ROOT")
                if qairt_root_value:
                    qairt_root = Path(qairt_root_value)
                else:
                    installed_root = Path("C:/Qualcomm/AIStack/QAIRT")
                    versions = sorted((path for path in installed_root.glob("*") if path.is_dir()), reverse=True)
                    if not versions:
                        raise FileNotFoundError(
                            "QAIRT was not found; set SEVENTH_SENSE_QAIRT_ROOT"
                        )
                    qairt_root = versions[0]
                target = "aarch64-windows-msvc"
                runner_path = Path(
                    os.getenv(
                        "SEVENTH_SENSE_QNN_RUNNER_PATH",
                        str(qairt_root / "bin" / target / "qnn-net-run.exe"),
                    )
                )
                backend_path = Path(
                    os.getenv(
                        "SEVENTH_SENSE_QNN_BACKEND_PATH",
                        str(qairt_root / "lib" / target / "QnnHtp.dll"),
                    )
                )
                session = QnnNetRunSession(
                    runner_path=runner_path,
                    backend_path=backend_path,
                    context_binary_path=context_path,
                    output_count=len(manifest["output"]["probabilities"]),
                    timeout_seconds=float(os.getenv("SEVENTH_SENSE_QNN_TIMEOUT_SECONDS", "20")),
                )
                return cls(
                    requested_mode=mode,
                    manifest_path=manifest_path,
                    session=session,
                    execution_provider=QnnNetRunSession.provider_name,
                    available_execution_providers=[QnnNetRunSession.provider_name],
                    manifest=manifest,
                )

            import onnxruntime as ort

            available = list(ort.get_available_providers())
            if mode in {"auto", "qnn"}:
                if "QNNExecutionProvider" not in available:
                    return cls(
                        requested_mode=mode,
                        manifest_path=manifest_path,
                        available_execution_providers=available,
                        reason="QNNExecutionProvider is not available in this Python/ONNX Runtime process",
                        manifest=manifest,
                    )
                qnn_backend_path = os.getenv("SEVENTH_SENSE_QNN_BACKEND_PATH", "QnnHtp.dll")
                providers = [
                    ("QNNExecutionProvider", {"backend_path": qnn_backend_path}),
                    "CPUExecutionProvider",
                ]
                session = ort.InferenceSession(str(model_path), providers=providers)
                selected = session.get_providers()[0]
                if selected != "QNNExecutionProvider":
                    return cls(
                        requested_mode=mode,
                        manifest_path=manifest_path,
                        available_execution_providers=available,
                        reason=f"QNN session fell back to {selected}",
                        manifest=manifest,
                    )
                return cls(
                    requested_mode=mode,
                    manifest_path=manifest_path,
                    session=session,
                    execution_provider=selected,
                    available_execution_providers=available,
                    manifest=manifest,
                )

            session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
            return cls(
                requested_mode=mode,
                manifest_path=manifest_path,
                session=session,
                execution_provider=session.get_providers()[0],
                available_execution_providers=available,
                manifest=manifest,
            )
        except Exception as exc:  # noqa: BLE001 - diagnostic object must preserve CPU fallback
            return cls(requested_mode=mode, manifest_path=manifest_path, reason=str(exc))

    def source_model_ids(self) -> dict[str, str]:
        return {item["target"]: item["model_id"] for item in self.manifest.get("source_models", [])}

    def compatible_with(self, active_model_ids: dict[str, str | None]) -> bool:
        source = self.source_model_ids()
        return bool(source) and all(active_model_ids.get(target) == model_id for target, model_id in source.items())

    def timed_predict(self, feature_values: dict[str, float | bool]) -> dict[str, float]:
        if not self.functional:
            raise RuntimeError(self.reason or "accelerated backend is not functional")
        feature_names = self.manifest["feature_names"]
        values = np.empty((1, len(feature_names)), dtype=np.float32)
        missing_mask = np.zeros_like(values)
        for index, feature in enumerate(feature_names):
            value = feature_values.get(feature)
            if value is None or (isinstance(value, float) and math.isnan(value)):
                values[0, index] = 0.0
                missing_mask[0, index] = 1.0
            else:
                values[0, index] = float(value)
        start = time.perf_counter()
        probabilities = self.session.run(None, {"features": values, "missing_mask": missing_mask})[0][0]
        self.latency_stats.record((time.perf_counter() - start) * 1000)
        targets = self.manifest["output"]["probabilities"]
        return {target: float(probabilities[index]) for index, target in enumerate(targets)}

    def status(self, active_model_ids: dict[str, str | None] | None = None) -> dict:
        return {
            "name": self.name,
            "functional": self.functional,
            "requested_mode": self.requested_mode,
            "execution_provider": self.execution_provider,
            "available_execution_providers": self.available_execution_providers,
            "manifest_path": str(self.manifest_path),
            "artifact_sha256": self.manifest.get("model_sha256"),
            "fidelity_gate": self.manifest.get("fidelity_gate"),
            "active_model_compatible": (
                self.compatible_with(active_model_ids) if active_model_ids is not None else None
            ),
            "reason": self.reason,
            "latency": self.latency_stats.summary(),
        }


_accelerated_backend: MultiTargetOnnxBackend | None = None


def get_accelerated_backend() -> MultiTargetOnnxBackend:
    global _accelerated_backend
    if _accelerated_backend is None:
        _accelerated_backend = MultiTargetOnnxBackend.from_environment()
    return _accelerated_backend
