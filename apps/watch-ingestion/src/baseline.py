"""Rolling personal baselines for HR and skin temperature.

A baseline is always relative to the *same user's own recent history*,
never a population norm or a clinical reference range — this is a
wellness/productivity signal tool, not a diagnostic one (see
`../../../PRIVACY.md`).
"""
from __future__ import annotations

from collections import deque
from typing import Deque, Optional

from watch_types import BaselineRelation, TrendDirection

DEFAULT_WINDOW_SIZE = 12
NEAR_BASELINE_BAND = 0.05  # fraction of baseline mean treated as "near"


class RollingBaseline:
    """Tracks a rolling mean for one scalar signal (HR or skin temp).

    Trend/relative-to-baseline judgments only become available once at
    least `min_samples_for_trend` values have been observed; before
    that everything reports as unavailable rather than guessing.
    """

    def __init__(self, window_size: int = DEFAULT_WINDOW_SIZE, min_samples_for_trend: int = 4) -> None:
        self._window: Deque[float] = deque(maxlen=window_size)
        self._min_samples_for_trend = min_samples_for_trend
        self._last_value: Optional[float] = None

    def update(self, value: Optional[float]) -> None:
        if value is None:
            return
        self._last_value = value
        self._window.append(value)

    @property
    def has_enough_data(self) -> bool:
        return len(self._window) >= self._min_samples_for_trend

    @property
    def mean(self) -> Optional[float]:
        if not self._window:
            return None
        return sum(self._window) / len(self._window)

    def trend(self) -> TrendDirection:
        if not self.has_enough_data or self._last_value is None:
            return TrendDirection.UNAVAILABLE
        mean = self.mean
        if mean is None or mean == 0:
            return TrendDirection.UNAVAILABLE
        delta_fraction = (self._last_value - mean) / abs(mean)
        if delta_fraction > NEAR_BASELINE_BAND:
            return TrendDirection.RISING
        if delta_fraction < -NEAR_BASELINE_BAND:
            return TrendDirection.FALLING
        return TrendDirection.STABLE

    def relative_to_baseline(self) -> BaselineRelation:
        if not self.has_enough_data or self._last_value is None:
            return BaselineRelation.UNAVAILABLE
        mean = self.mean
        if mean is None or mean == 0:
            return BaselineRelation.UNAVAILABLE
        delta_fraction = (self._last_value - mean) / abs(mean)
        if delta_fraction > NEAR_BASELINE_BAND:
            return BaselineRelation.ABOVE_BASELINE
        if delta_fraction < -NEAR_BASELINE_BAND:
            return BaselineRelation.BELOW_BASELINE
        return BaselineRelation.NEAR_BASELINE


class WatchBaselineTracker:
    """Bundles the two per-user baselines the watch pipeline maintains."""

    def __init__(self, window_size: int = DEFAULT_WINDOW_SIZE) -> None:
        self.hr = RollingBaseline(window_size=window_size)
        self.skin_temp = RollingBaseline(window_size=window_size)

    def update(self, hr_bpm: Optional[float], skin_temp_c: Optional[float]) -> None:
        self.hr.update(hr_bpm)
        self.skin_temp.update(skin_temp_c)
