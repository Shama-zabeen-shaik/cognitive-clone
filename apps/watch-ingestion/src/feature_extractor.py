"""Turns raw `WatchSample`s into `WatchFeatureFrame`s.

Only ever emits fields from the allowed-outputs list in
`../docs/integration-contract.md`. Never derives or infers anything
resembling the forbidden-outputs list there (no emotional/medical
labels) — this module has no concept of "stress" or "anxiety" and
must stay that way.
"""
from __future__ import annotations

from collections import deque
from typing import Deque, Optional

from baseline import WatchBaselineTracker
from watch_types import (
    BaselineRelation,
    SignalQuality,
    TrendDirection,
    WatchFeatureFrame,
    WatchSample,
)

STILLNESS_THRESHOLD = 0.08  # accel_magnitude below this counts as "still"
MOVEMENT_RESET_THRESHOLD = 0.35  # a spike above this after stillness resets the timer
VARIABILITY_WINDOW = 8


class WatchFeatureExtractor:
    """Stateful extractor — one instance per watch device/session.

    Call `process(sample)` for each incoming `WatchSample`; get back
    the corresponding `WatchFeatureFrame`. State (stillness timer,
    motion history, baselines) persists across calls.
    """

    def __init__(self, baseline_window_size: int = 12) -> None:
        self._baseline = WatchBaselineTracker(window_size=baseline_window_size)
        self._motion_history: Deque[float] = deque(maxlen=VARIABILITY_WINDOW)
        self._stillness_start_ts: Optional[str] = None
        self._was_still = False
        self._sample_count = 0

    def process(self, sample: WatchSample) -> WatchFeatureFrame:
        self._sample_count += 1
        self._motion_history.append(sample.accel_magnitude)
        self._baseline.update(sample.hr_bpm, sample.skin_temp_c)

        is_still = sample.accel_magnitude < STILLNESS_THRESHOLD
        movement_reset_detected = self._update_stillness(sample, is_still)
        stillness_minutes = self._stillness_duration_minutes(sample, is_still)

        return WatchFeatureFrame(
            device_id=sample.device_id,
            timestamp=sample.timestamp,
            watch_connected=sample.connected,
            activity_level=self._activity_level(),
            motion_variability=self._motion_variability(),
            stillness_duration_minutes=stillness_minutes,
            movement_reset_detected=movement_reset_detected,
            confidence_score=self._confidence_score(sample),
            hr_trend=self._baseline.hr.trend() if sample.hr_bpm is not None else TrendDirection.UNAVAILABLE,
            hr_relative_to_baseline=(
                self._baseline.hr.relative_to_baseline()
                if sample.hr_bpm is not None
                else BaselineRelation.UNAVAILABLE
            ),
            hr_signal_quality=sample.hr_quality,
            skin_temp_trend=(
                self._baseline.skin_temp.trend() if sample.skin_temp_c is not None else TrendDirection.UNAVAILABLE
            ),
            skin_temp_relative_to_baseline=(
                self._baseline.skin_temp.relative_to_baseline()
                if sample.skin_temp_c is not None
                else BaselineRelation.UNAVAILABLE
            ),
            ambient_light_level=sample.ambient_lux,
            battery_level_if_available=sample.battery_pct,
        )

    def _activity_level(self) -> float:
        if not self._motion_history:
            return 0.0
        return round(sum(self._motion_history) / len(self._motion_history), 4)

    def _motion_variability(self) -> float:
        n = len(self._motion_history)
        if n < 2:
            return 0.0
        mean = sum(self._motion_history) / n
        variance = sum((v - mean) ** 2 for v in self._motion_history) / n
        return round(variance ** 0.5, 4)

    def _update_stillness(self, sample: WatchSample, is_still: bool) -> bool:
        movement_reset_detected = False
        if is_still and not self._was_still:
            self._stillness_start_ts = sample.timestamp
        elif not is_still and self._was_still and sample.accel_magnitude >= MOVEMENT_RESET_THRESHOLD:
            movement_reset_detected = True
            self._stillness_start_ts = None
        elif not is_still:
            self._stillness_start_ts = None
        self._was_still = is_still
        return movement_reset_detected

    def _stillness_duration_minutes(self, sample: WatchSample, is_still: bool) -> float:
        if not is_still or self._stillness_start_ts is None:
            return 0.0
        start_s = _parse_iso_seconds(self._stillness_start_ts)
        now_s = _parse_iso_seconds(sample.timestamp)
        if start_s is None or now_s is None:
            return 0.0
        return round(max(0.0, now_s - start_s) / 60.0, 2)

    def _confidence_score(self, sample: WatchSample) -> float:
        """Coarse confidence in this frame's derived values, 0-1.

        Lower when the device is disconnected, when we don't have
        enough history yet for variability/baseline features, or when
        HR signal quality is explicitly reported as poor.
        """
        if not sample.connected:
            return 0.0
        score = 1.0
        if len(self._motion_history) < VARIABILITY_WINDOW:
            score -= 0.2 * (1 - len(self._motion_history) / VARIABILITY_WINDOW)
        if sample.hr_bpm is not None and sample.hr_quality == SignalQuality.POOR:
            score -= 0.3
        elif sample.hr_bpm is not None and sample.hr_quality == SignalQuality.UNAVAILABLE:
            score -= 0.1
        return round(max(0.0, min(1.0, score)), 3)


def _parse_iso_seconds(timestamp: str) -> Optional[float]:
    import datetime

    try:
        dt = datetime.datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
        return dt.replace(tzinfo=datetime.timezone.utc).timestamp()
    except ValueError:
        return None
