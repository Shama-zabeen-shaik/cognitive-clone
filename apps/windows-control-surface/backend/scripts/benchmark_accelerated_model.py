"""Benchmark the portable multi-target ONNX model on an explicit provider."""

from __future__ import annotations

import argparse
import json
import platform
import time
from hashlib import sha256
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pandas as pd

from app.core.paths import sample_data_path, scoring_engine_dir
from app.inference.npu_export import prepare_inputs


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=scoring_engine_dir() / "deployment" / "npu" / "manifest.json",
    )
    parser.add_argument("--provider", choices=("cpu", "qnn"), required=True)
    parser.add_argument("--qnn-backend", default="QnnHtp.dll")
    parser.add_argument("--warmup", type=int, default=100)
    parser.add_argument("--iterations", type=int, default=2000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    model_path = Path(manifest["model_path"])
    if not model_path.is_absolute():
        model_path = args.manifest.parent / model_path
    actual_hash = sha256(model_path.read_bytes()).hexdigest()
    if actual_hash != manifest["model_sha256"]:
        raise RuntimeError("Model hash does not match the manifest")

    available = ort.get_available_providers()
    requested = "QNNExecutionProvider" if args.provider == "qnn" else "CPUExecutionProvider"
    if requested not in available:
        raise RuntimeError(f"{requested} is unavailable; this process exposes {available}")
    providers = (
        [("QNNExecutionProvider", {"backend_path": args.qnn_backend}), "CPUExecutionProvider"]
        if args.provider == "qnn"
        else ["CPUExecutionProvider"]
    )
    session = ort.InferenceSession(str(model_path), providers=providers)
    selected = session.get_providers()[0]
    if selected != requested:
        raise RuntimeError(f"Requested {requested}, but ONNX Runtime selected {selected}")

    feature_names = manifest["feature_names"]
    frame = pd.read_csv(sample_data_path())[feature_names].astype(float)
    values, missing_mask = prepare_inputs(frame, feature_names)
    sample_count = len(values)

    for index in range(args.warmup):
        row = index % sample_count
        session.run(None, {"features": values[row : row + 1], "missing_mask": missing_mask[row : row + 1]})

    latencies = np.empty(args.iterations, dtype=np.float64)
    for index in range(args.iterations):
        row = index % sample_count
        start = time.perf_counter_ns()
        session.run(None, {"features": values[row : row + 1], "missing_mask": missing_mask[row : row + 1]})
        latencies[index] = (time.perf_counter_ns() - start) / 1_000_000.0

    report = {
        "model_sha256": actual_hash,
        "manifest": str(args.manifest.resolve()),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "onnxruntime": ort.__version__,
        "available_execution_providers": available,
        "requested_execution_provider": requested,
        "selected_execution_provider": selected,
        "warmup_iterations": args.warmup,
        "measured_iterations": args.iterations,
        "latency_ms": {
            "mean": float(latencies.mean()),
            "p50": float(np.quantile(latencies, 0.50)),
            "p95": float(np.quantile(latencies, 0.95)),
            "p99": float(np.quantile(latencies, 0.99)),
            "min": float(latencies.min()),
            "max": float(latencies.max()),
        },
        "throughput_inferences_per_second": float(1000.0 / latencies.mean()),
        "power_energy": "not_measured_by_this_script_use_QUAD_local_profile",
    }
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

