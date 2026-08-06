"""ARM64 QNN NetRun bridge for the x64 Python control surface.

This is an explicit transitional integration: it executes the validated cached
context on Hexagon, but starts qnn-net-run for each request.  It must never be
reported as the lower-overhead resident QNN runtime planned for production.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np


class QnnNetRunSession:
    """Small ONNX-Session-shaped adapter around the native ARM64 QNN runner."""

    provider_name = "QNNNetRunCli"

    def __init__(
        self,
        *,
        runner_path: Path,
        backend_path: Path,
        context_binary_path: Path,
        output_count: int,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.runner_path = runner_path
        self.backend_path = backend_path
        self.context_binary_path = context_binary_path
        self.output_count = output_count
        self.timeout_seconds = timeout_seconds
        for label, path in {
            "QNN runner": runner_path,
            "QNN HTP backend": backend_path,
            "QNN context binary": context_binary_path,
        }.items():
            if not path.is_file():
                raise FileNotFoundError(f"{label} not found: {path}")

    def run(self, _outputs, inputs: dict[str, np.ndarray]) -> list[np.ndarray]:
        features = np.asarray(inputs["features"], dtype=np.float32)
        missing_mask = np.asarray(inputs["missing_mask"], dtype=np.float32)
        if features.ndim != 2 or features.shape[0] != 1:
            raise ValueError(f"features must have fixed batch shape [1,N], got {features.shape}")
        if missing_mask.shape != features.shape:
            raise ValueError(
                f"missing_mask shape {missing_mask.shape} does not match features {features.shape}"
            )
        if not np.isfinite(features).all() or not np.isfinite(missing_mask).all():
            raise ValueError("QNN inputs must contain only finite values")

        with tempfile.TemporaryDirectory(prefix="seventh-sense-qnn-") as temp_dir:
            work_dir = Path(temp_dir)
            features_path = work_dir / "features.raw"
            missing_path = work_dir / "missing_mask.raw"
            input_list_path = work_dir / "input_list.txt"
            output_dir = work_dir / "output"
            features.tofile(features_path)
            missing_mask.tofile(missing_path)
            input_list_path.write_text(
                f"features:={features_path} missing_mask:={missing_path}\n",
                encoding="utf-8",
            )

            command = [
                str(self.runner_path),
                "--backend",
                str(self.backend_path),
                "--retrieve_context",
                str(self.context_binary_path),
                "--input_list",
                str(input_list_path),
                "--output_dir",
                str(output_dir),
                "--use_native_input_files",
                "--use_native_output_files",
                "--synchronous",
            ]
            environment = os.environ.copy()
            environment["PATH"] = str(self.backend_path.parent) + os.pathsep + environment.get("PATH", "")
            result = subprocess.run(
                command,
                cwd=work_dir,
                env=environment,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
            if result.returncode != 0:
                diagnostic = (result.stderr or result.stdout).strip()[-2000:]
                raise RuntimeError(f"qnn-net-run failed with exit {result.returncode}: {diagnostic}")

            output_path = output_dir / "Result_0" / "probabilities.raw"
            if not output_path.is_file():
                raise RuntimeError("qnn-net-run completed without probabilities.raw")
            probabilities = np.fromfile(output_path, dtype=np.float32)
            if probabilities.shape != (self.output_count,):
                raise RuntimeError(
                    f"QNN returned {probabilities.shape}, expected ({self.output_count},)"
                )
            if not np.isfinite(probabilities).all():
                raise RuntimeError("QNN returned non-finite probabilities")
            return [probabilities.reshape(1, self.output_count)]
