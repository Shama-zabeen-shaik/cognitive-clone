"""Personal baseline engine for watch-derived features.

Implements a user-owned rolling baseline using robust statistics:
- Rolling median and median absolute deviation (MAD) for HR and skin temp
- Exponentially weighted moving average (EWMA) for trend tracking
- Separate baseline dimensions: HR, motion variability, stillness, skin temp
- Baseline maturity tracking (0.0 → 1.0)
- Freeze rules: no update during poor quality, intervention, high-load, etc.

No population-level medical thresholds. No diagnosis. No medical claims.
All windows and thresholds are configurable.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Deque, Optional, Tuple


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
    hr_window: int = 60
    motion_window: int = 60
    stillness_window: int = 30
    skin_temp_window: int = 60

    # EWMA alpha for trend tracking (0 < alpha < 1; lower = smoother)
    ewma_alpha: float = 0.1

    # Minimum signal quality to accept a sample into the baseline
    min_quality_for_update: float = 0.3

    # Outlier rejection: reject samples more than this many MADs from median
    outlier_mad_threshold: float = 5.0

    # HR range sanity check (bpm)
    hr_min_bpm: float = 30.0
    hr_max_bpm: float = 220.0

    # Skin temp range sanity check (°C relative to baseline, not absolute)
    skin_temp_rel_min: float = -5.0
    skin_temp_rel_max: float = 5.0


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
        """Returns value - median (deviation from personal baseline)."""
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
    """User-owned personal baseline engine.

    Tracks separate baseline dimensions for HR, motion variability, stillness,
    and skin temperature. Emits relative-to-baseline features only when
    baseline maturity is sufficient.

    Freeze rules (no update when):
    - Signal quality is below threshold
    - Watch is not worn (if detectable)
    - An intervention is actively running
    - The central state is in a high-load or recovery period
    - The user has paused sensing
    - The sample is an outlier (MAD-based rejection)
    - The value is outside the sanity-check range
    """

    def __init__(self, config: BaselineConfig | None = None) -> None:
        self.config = config or BaselineConfig()
        self._hr = _DimensionBaseline(
            window=self.config.hr_window,
            ewma_alpha=self.config.ewma_alpha,
        )
        self._motion = _DimensionBaseline(
            window=self.config.motion_window,
            ewma_alpha=self.config.ewma_alpha,
        )
        self._stillness = _DimensionBaseline(
            window=self.config.stillness_window,
            ewma_alpha=self.config.ewma_alpha,
        )
        self._skin_temp = _DimensionBaseline(
            window=self.config.skin_temp_window,
            ewma_alpha=self.config.ewma_alpha,
        )
        self._frozen: bool = False
        self._freeze_reason: str = ""

    # ---- freeze control -----------------------------------------------------

    def freeze(self, reason: str = "") -> None:
        """Pause baseline updates (intervention active, high-load, etc.)."""
        self._frozen = True
        self._freeze_reason = reason

    def unfreeze(self) -> None:
        self._frozen = False
        self._freeze_reason = ""

    @property
    def is_frozen(self) -> bool:
        return self._frozen

    # ---- maturity -----------------------------------------------------------

    @property
    def maturity(self) -> float:
        """0.0 = no data, 1.0 = fully mature baseline."""
        max_count = max(
            self._hr.sample_count,
            self._motion.sample_count,
            self._stillness.sample_count,
        )
        if max_count < self.config.min_samples_for_maturity:
            return 0.0
        ratio = (max_count - self.config.min_samples_for_maturity) / max(
            1, self.config.full_maturity_samples - self.config.min_samples_for_maturity
        )
        return min(1.0, ratio)

    # ---- update methods -----------------------------------------------------

    def update_hr(
        self,
        hr_bpm: float,
        quality: float = 1.0,
        watch_worn: bool = True,
        intervention_active: bool = False,
    ) -> None:
        """Update HR baseline. Rejects poor quality, outliers, and out-of-range."""
        if self._frozen:
            return
        if not watch_worn:
            return
        if intervention_active:
            return
        if quality < self.config.min_quality_for_update:
            return
        if not (self.config.hr_min_bpm <= hr_bpm <= self.config.hr_max_bpm):
            return
        if self._hr.sample_count >= self.config.min_samples_for_maturity:
            if self._hr.is_outlier(hr_bpm, self.config.outlier_mad_threshold):
                return
        self._hr.update(hr_bpm)

    def update_motion(
        self,
        motion_variability: float,
        quality: float = 1.0,
        watch_worn: bool = True,
        intervention_active: bool = False,
    ) -> None:
        if self._frozen:
            return
        if not watch_worn:
            return
        if intervention_active:
            return
        if quality < self.config.min_quality_for_update:
            return
        if not (0.0 <= motion_variability <= 1.0):
            return
        self._motion.update(motion_variability)

    def update_stillness(
        self,
        stillness_minutes: float,
        watch_worn: bool = True,
        intervention_active: bool = False,
    ) -> None:
        if self._frozen:
            return
        if not watch_worn:
            return
        if intervention_active:
            return
        if stillness_minutes < 0:
            return
        self._stillness.update(stillness_minutes)

    def update_skin_temp(
        self,
        temp_relative: float,
        quality: float = 1.0,
        watch_worn: bool = True,
        intervention_active: bool = False,
    ) -> None:
        if self._frozen:
            return
        if not watch_worn:
            return
        if intervention_active:
            return
        if quality < self.config.min_quality_for_update:
            return
        if not (self.config.skin_temp_rel_min <= temp_relative <= self.config.skin_temp_rel_max):
            return
        self._skin_temp.update(temp_relative)

    # ---- feature output -----------------------------------------------------

    def hr_relative_to_baseline(self, hr_bpm: float) -> float | None:
        """Returns HR deviation from personal median, or None if immature."""
        if self._hr.sample_count < self.config.min_samples_for_maturity:
            return None
        return self._hr.relative_to_baseline(hr_bpm)

    def motion_relative_to_baseline(self, motion_variability: float) -> float | None:
        if self._motion.sample_count < self.config.min_samples_for_maturity:
            return None
        return self._motion.relative_to_baseline(motion_variability)

    def stillness_relative_to_baseline(self, stillness_minutes: float) -> float | None:
        if self._stillness.sample_count < self.config.min_samples_for_maturity:
            return None
        return self._stillness.relative_to_baseline(stillness_minutes)

    def skin_temp_relative_to_baseline(self, temp_relative: float) -> float | None:
        if self._skin_temp.sample_count < self.config.min_samples_for_maturity:
            return None
        return self._skin_temp.relative_to_baseline(temp_relative)

    def hr_trend(self) -> str:
        """Coarse HR trend from EWMA vs. median."""
        if self._hr.sample_count < self.config.min_samples_for_maturity:
            return "unavailable"
        diff = self._hr.ewma - self._hr.median
        if diff > 3.0:
            return "rising"
        if diff < -3.0:
            return "falling"
        return "stable"

    def skin_temp_trend(self) -> str:
        if self._skin_temp.sample_count < self.config.min_samples_for_maturity:
            return "unavailable"
        diff = self._skin_temp.ewma - self._skin_temp.median
        if diff > 0.2:
            return "rising"
        if diff < -0.2:
            return "falling"
        return "stable"

    # ---- management ---------------------------------------------------------

    def reset(self) -> None:
        """Reset all baseline dimensions (user-initiated or session restart)."""
        self.__init__(self.config)

    def export_metadata(self) -> dict:
        """Export derived baseline metadata (no raw physiological values)."""
        return {
            "maturity": self.maturity,
            "hr_sample_count": self._hr.sample_count,
            "motion_sample_count": self._motion.sample_count,
            "stillness_sample_count": self._stillness.sample_count,
            "skin_temp_sample_count": self._skin_temp.sample_count,
            "is_frozen": self._frozen,
            "freeze_reason": self._freeze_reason,
            "hr_trend": self.hr_trend(),
            "skin_temp_trend": self.skin_temp_trend(),
        }
