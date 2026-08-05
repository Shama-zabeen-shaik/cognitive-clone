"""Inference backend abstraction.

SklearnBackend is the only functional backend today. OnnxRuntimeBackend and
QualcommBackend are explicit, honestly-labeled placeholders for the
Snapdragon X Elite NPU path described in docs/edge-first-architecture.md —
CLAUDE execution rule: never label a placeholder backend as functional, and
never claim NPU execution unless it is verified.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class InferenceLatencyStats:
    last_latency_ms: float | None = None
    latencies_ms: list[float] = field(default_factory=list)

    def record(self, latency_ms: float) -> None:
        self.last_latency_ms = latency_ms
        self.latencies_ms.append(latency_ms)
        if len(self.latencies_ms) > 200:
            self.latencies_ms = self.latencies_ms[-200:]

    @property
    def average_latency_ms(self) -> float | None:
        if not self.latencies_ms:
            return None
        return sum(self.latencies_ms) / len(self.latencies_ms)


class InferenceBackend(ABC):
    name: str
    functional: bool

    def __init__(self) -> None:
        self.latency_stats = InferenceLatencyStats()

    @abstractmethod
    def predict_proba(self, model, feature_row: pd.DataFrame) -> float:
        """Return P(positive class) for a single-row feature DataFrame."""

    def timed_predict_proba(self, model, feature_row: pd.DataFrame) -> float:
        start = time.perf_counter()
        result = self.predict_proba(model, feature_row)
        self.latency_stats.record((time.perf_counter() - start) * 1000)
        return result

    def status(self) -> dict:
        return {
            "name": self.name,
            "functional": self.functional,
            "average_inference_latency_ms": self.latency_stats.average_latency_ms,
            "last_inference_latency_ms": self.latency_stats.last_latency_ms,
        }


class SklearnBackend(InferenceBackend):
    name = "sklearn_cpu"
    functional = True

    def predict_proba(self, model, feature_row: pd.DataFrame) -> float:
        proba = model.predict_proba(feature_row)
        return float(proba[0, 1])


class OnnxRuntimeBackend(InferenceBackend):
    """Placeholder for a future ONNX Runtime execution path. Not implemented
    — calling predict_proba raises rather than silently falling back, so a
    caller can never mistake this for a working backend."""

    name = "onnxruntime"
    functional = False

    def predict_proba(self, model, feature_row: pd.DataFrame) -> float:
        raise NotImplementedError(
            "OnnxRuntimeBackend is a placeholder — no ONNX export/runtime integration exists yet. "
            "See docs/edge-first-architecture.md for the intended QUAD convert_model path."
        )

    def status(self) -> dict:
        return {**super().status(), "reason": "not implemented — placeholder only"}


class QualcommBackend(InferenceBackend):
    """Placeholder for a future Hexagon NPU (QNN/SNPE) execution path via
    QUAD. Not implemented — see docs/edge-first-architecture.md."""

    name = "qualcomm_npu"
    functional = False

    def predict_proba(self, model, feature_row: pd.DataFrame) -> float:
        raise NotImplementedError(
            "QualcommBackend is a placeholder — no verified QNN/SNPE runtime integration exists yet."
        )

    def status(self) -> dict:
        return {**super().status(), "reason": "not implemented — placeholder only, no verified NPU runtime"}


def get_default_backend() -> InferenceBackend:
    return SklearnBackend()
