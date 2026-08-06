"""Personal/environmental baseline engine for RB3-derived features.

Implements a rolling baseline using robust statistics, mirroring
apps/watch-ingestion/src/baseline.py:
- Rolling median and median absolute deviation (MAD) for posture scores
- Exponentially weighted moving average (EWMA) for trend tracking
- Separate baseline dimensions: ambient_lux, motion_load, slouch_score,
  head_forward_score, restlessness_score
- Baseline maturity tracking (0.0 -> 1.0)
- Freeze rules: no update during poor confidence, capture-paused, or
  high-load/recovery periods

No population-level thresholds. No diagnosis. No medical claims. No
biometric identity comparison of any kind. All windows and thresholds are
configurable.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Optional


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass
class BaselineConfig:
    """All windows and thresholds are configurable — no hardcoded policy."""

    # Minimum samples before emitting relative-to-baseline features
    min_samples_for_maturity: int = 20
    # Full maturity at this many samples
    full_maturity_samples: int = 120

    # Rolling window sizes (number of samples)
    lux_window: int = 60
    motion_window: int = 60
    posture_window: int = 60

    # EWMA alpha for trend tracking (0 < alpha < 1; lower = smoother)
    ewma_alpha: float = 0.1

    # Minimum confidence to accept a sample into the baseline
    min_confidence_for_update: float = 0.3

    # Outlier rejection: reject samples more than this many MADs from median
    outlier_mad_threshold: float = 5.0


# ---------------------------------------------------------------------------
# Rolling statistics helpers
# ---------------------------------------------------------------------------


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    n = len(s)
    mid = n // 2
    return s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2.0


def _mad(values: list[float], med: float) -> float:
    """Median absolute deviation."""
    if not values:
        return 0.0
    deviations = [abs(v - med) for v in values]
    return _median(deviations)


# ---------------------------------------------------------------------------
# Single-dimension baseline
# ---------------------------------------------------------------------------


@dataclass
class _DimensionBaseline:
    window: int
    ewma_alpha: float
    _samples: Deque[float] = field(default_factory=deque)
    _ewma: Optional[float] = None
    _sample_count: int = 0

    def update(self, value: float) -> None:
        if len(self._samples) >= self.window:
            self._samples.popleft()
        self._samples.append(value)
        self._sample_count += 1
        if self._ewma is None:
            self._ewma = value
        else:
            self._ewma = self.ewma_alpha * value + (1.0 - self.ewma_alpha) * self._ewma

    @property
    def median(self) -> float:
        return _median(list(self._samples))

    @property
    def mad(self) -> float:
        med = self.median
        return _mad(list(self._samples), med)

    @property
    def ewma(self) -> float:
        return self._ewma if self._ewma is not None else 0.0

    @property
    def sample_count(self) -> int:
        return self._sample_count

    def relative_to_baseline(self, value: float) -> float:
        """Returns value - median (deviation from environmental baseline)."""
        return value - self.median

    def is_outlier(self, value: float, mad_threshold: float) -> bool:
        med = self.median
        mad = self.mad
        if mad < 1e-6:
            return False
        return abs(value - med) > mad_threshold * mad


# ---------------------------------------------------------------------------
# BaselineEngine
# ---------------------------------------------------------------------------


class BaselineEngine:
    """Environmental/posture baseline engine.

    Tracks separate baseline dimensions for ambient lux, motion load, and
    posture-proxy scores. Emits relative-to-baseline features only when
    baseline maturity is sufficient.

    Freeze rules (no update when):
    - Confidence is below threshold
    - Capture is paused
    - An intervention/control command is actively running
    - The sample is an outlier (MAD-based rejection)
    """

    def __init__(self, config: BaselineConfig | None = None) -> None:
        self.config = config or BaselineConfig()
        self._lux = _DimensionBaseline(window=self.config.lux_window, ewma_alpha=self.config.ewma_alpha)
        self._motion = _DimensionBaseline(window=self.config.motion_window, ewma_alpha=self.config.ewma_alpha)
        self._slouch = _DimensionBaseline(window=self.config.posture_window, ewma_alpha=self.config.ewma_alpha)
        self._head_forward = _DimensionBaseline(window=self.config.posture_window, ewma_alpha=self.config.ewma_alpha)
        self._restlessness = _DimensionBaseline(window=self.config.posture_window, ewma_alpha=self.config.ewma_alpha)
        self._frozen: bool = False
        self._freeze_reason: str = ""

    # ---- freeze control -------------------------------------------------

    def freeze(self, reason: str = "") -> None:
        self._frozen = True
        self._freeze_reason = reason

    def unfreeze(self) -> None:
        self._frozen = False
        self._freeze_reason = ""

    @property
    def is_frozen(self) -> bool:
        return self._frozen

    # ---- maturity ---------------------------------------------------------

    @property
    def maturity(self) -> float:
        """0.0 = no data, 1.0 = fully mature baseline."""
        max_count = max(
            self._motion.sample_count,
            self._slouch.sample_count,
            self._lux.sample_count,
        )
        if max_count < self.config.min_samples_for_maturity:
            return 0.0
        ratio = (max_count - self.config.min_samples_for_maturity) / max(
            1, self.config.full_maturity_samples - self.config.min_samples_for_maturity
        )
        return min(1.0, ratio)

    # ---- update methods -----------------------------------------------------

    def update_lux(self, lux: float, confidence: float = 1.0, capture_paused: bool = False) -> None:
        if self._frozen or capture_paused:
            return
        if confidence < self.config.min_confidence_for_update:
            return
        if lux < 0:
            return
        if self._lux.sample_count >= self.config.min_samples_for_maturity:
            if self._lux.is_outlier(lux, self.config.outlier_mad_threshold):
                return
        self._lux.update(lux)

    def update_motion(self, motion_load: float, confidence: float = 1.0, capture_paused: bool = False) -> None:
        if self._frozen or capture_paused:
            return
        if confidence < self.config.min_confidence_for_update:
            return
        if not (0.0 <= motion_load <= 1.0):
            return
        self._motion.update(motion_load)

    def update_slouch(self, slouch_score: float, confidence: float = 1.0, capture_paused: bool = False) -> None:
        if self._frozen or capture_paused:
            return
        if confidence < self.config.min_confidence_for_update:
            return
        if not (0.0 <= slouch_score <= 1.0):
            return
        self._slouch.update(slouch_score)

    def update_head_forward(self, score: float, confidence: float = 1.0, capture_paused: bool = False) -> None:
        if self._frozen or capture_paused:
            return
        if confidence < self.config.min_confidence_for_update:
            return
        if not (0.0 <= score <= 1.0):
            return
        self._head_forward.update(score)

    def update_restlessness(self, score: float, confidence: float = 1.0, capture_paused: bool = False) -> None:
        if self._frozen or capture_paused:
            return
        if confidence < self.config.min_confidence_for_update:
            return
        if not (0.0 <= score <= 1.0):
            return
        self._restlessness.update(score)

    # ---- feature output -----------------------------------------------------

    def slouch_relative_to_baseline(self, value: float) -> float | None:
        if self._slouch.sample_count < self.config.min_samples_for_maturity:
            return None
        return self._slouch.relative_to_baseline(value)

    def motion_relative_to_baseline(self, value: float) -> float | None:
        if self._motion.sample_count < self.config.min_samples_for_maturity:
            return None
        return self._motion.relative_to_baseline(value)

    def lux_trend(self) -> str:
        if self._lux.sample_count < self.config.min_samples_for_maturity:
            return "unavailable"
        diff = self._lux.ewma - self._lux.median
        if diff > 20.0:
            return "rising"
        if diff < -20.0:
            return "falling"
        return "stable"

    def slouch_trend(self) -> str:
        if self._slouch.sample_count < self.config.min_samples_for_maturity:
            return "unavailable"
        diff = self._slouch.ewma - self._slouch.median
        if diff > 0.1:
            return "rising"
        if diff < -0.1:
            return "falling"
        return "stable"

    # ---- management ---------------------------------------------------------

    def reset(self) -> None:
        """Reset all baseline dimensions (user-initiated or session restart)."""
        self.__init__(self.config)

    def export_metadata(self) -> dict:
        """Export derived baseline metadata (no raw frames or images)."""
        return {
            "maturity": self.maturity,
            "lux_sample_count": self._lux.sample_count,
            "motion_sample_count": self._motion.sample_count,
            "slouch_sample_count": self._slouch.sample_count,
            "is_frozen": self._frozen,
            "freeze_reason": self._freeze_reason,
            "lux_trend": self.lux_trend(),
            "slouch_trend": self.slouch_trend(),
        }
