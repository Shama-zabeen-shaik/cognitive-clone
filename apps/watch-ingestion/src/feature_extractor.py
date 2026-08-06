"""Rolling feature extraction for watch-derived signals.

Implements configurable rolling windows (30s, 2min, 5min) over motion, HR,
and skin-temperature samples. Tolerates irregular sampling, uses sample
timestamps rather than arrival time, quantifies coverage, and degrades
gracefully when data is sparse or unavailable.

No raw physiological streams are persisted or sent to the backend.
Only derived features (trends, relative values, quality scores) leave this
module. No diagnosis, no medical claims.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Deque, NamedTuple, Optional


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass
class FeatureExtractorConfig:
    """All windows and thresholds are configurable."""

    # Rolling window durations
    short_window_seconds: float = 30.0
    medium_window_seconds: float = 120.0
    long_window_seconds: float = 300.0

    # Minimum sample coverage ratio to emit features with full confidence
    min_coverage_for_full_confidence: float = 0.5

    # Expected sample interval (seconds) — used to estimate coverage
    expected_sample_interval_seconds: float = 5.0

    # Sanity-check bounds for raw motion intensity (0–1 unitless)
    motion_min: float = 0.0
    motion_max: float = 1.0

    # Stillness threshold: activity_level below this → considered still
    stillness_threshold: float = 0.1

    # HR bounds for sanity check (bpm)
    hr_min_bpm: float = 30.0
    hr_max_bpm: float = 220.0

    # Minimum quality to include a sample in feature computation
    min_quality: float = 0.1


# ---------------------------------------------------------------------------
# Timestamped sample
# ---------------------------------------------------------------------------


@dataclass
class TimestampedSample:
    timestamp: datetime
    value: float
    quality: float = 1.0


# ---------------------------------------------------------------------------
# Rolling window buffer
# ---------------------------------------------------------------------------


class RollingWindowBuffer:
    """Fixed-duration rolling buffer of timestamped samples.

    Uses sample timestamps (not arrival time) for window membership.
    Tolerates irregular sampling and clock skew.
    """

    def __init__(self, window_seconds: float) -> None:
        self._window = timedelta(seconds=window_seconds)
        self._samples: Deque[TimestampedSample] = deque()

    def add(self, sample: TimestampedSample) -> None:
        """Add a sample and evict samples outside the window."""
        self._samples.append(sample)
        self._evict(sample.timestamp)

    def _evict(self, now: datetime) -> None:
        cutoff = now - self._window
        while self._samples and self._samples[0].timestamp < cutoff:
            self._samples.popleft()

    def values(self, min_quality: float = 0.0) -> list[float]:
        return [s.value for s in self._samples if s.quality >= min_quality]

    def qualities(self) -> list[float]:
        return [s.quality for s in self._samples]

    def count(self) -> int:
        return len(self._samples)

    def coverage(self, expected_interval_seconds: float) -> float:
        """Estimated sample coverage ratio (0.0–1.0)."""
        if not self._samples:
            return 0.0
        span = (self._samples[-1].timestamp - self._samples[0].timestamp).total_seconds()
        if span <= 0:
            return 1.0 if len(self._samples) >= 1 else 0.0
        expected = span / max(0.001, expected_interval_seconds)
        return min(1.0, len(self._samples) / max(1.0, expected))

    def mean_quality(self) -> float:
        q = self.qualities()
        return sum(q) / len(q) if q else 0.0

    def clear(self) -> None:
        self._samples.clear()


# ---------------------------------------------------------------------------
# Feature output
# ---------------------------------------------------------------------------


@dataclass
class WatchFeatures:
    """Derived features from a single extraction pass.

    All values are derived — no raw physiological data. Confidence reflects
    data completeness and quality, not a medical certainty.
    """

    # Motion
    activity_level: float = 0.0          # 0–1 unitless
    activity_confidence: float = 0.0
    motion_variability: float = 0.0      # std dev of recent activity levels
    motion_intensity: float = 0.0        # mean of recent activity levels
    stillness_duration_minutes: float = 0.0
    movement_reset_detected: bool = False

    # HR (only when quality > 0)
    hr_trend: str = "unavailable"
    hr_relative_to_baseline: Optional[float] = None
    hr_signal_quality: float = 0.0

    # Skin temperature (only when quality > 0)
    skin_temp_trend: str = "unavailable"
    skin_temp_relative_to_baseline: Optional[float] = None
    skin_temp_signal_quality: float = 0.0

    # Data quality
    sample_coverage: float = 0.0
    missingness_ratio: float = 0.0
    confidence_score: float = 0.0
    signal_freshness_ms: int = 0


# ---------------------------------------------------------------------------
# FeatureExtractor
# ---------------------------------------------------------------------------


class FeatureExtractor:
    """Extracts rolling features from watch sensor samples.

    Maintains three rolling windows (short/medium/long) for each signal
    dimension. Uses sample timestamps for window membership. Degrades
    gracefully when data is sparse or unavailable.
    """

    def __init__(self, config: FeatureExtractorConfig | None = None) -> None:
        self.config = config or FeatureExtractorConfig()

        # Motion buffers (three windows)
        self._motion_short = RollingWindowBuffer(self.config.short_window_seconds)
        self._motion_medium = RollingWindowBuffer(self.config.medium_window_seconds)
        self._motion_long = RollingWindowBuffer(self.config.long_window_seconds)

        # HR buffers
        self._hr_short = RollingWindowBuffer(self.config.short_window_seconds)
        self._hr_medium = RollingWindowBuffer(self.config.medium_window_seconds)

        # Skin temp buffers
        self._temp_medium = RollingWindowBuffer(self.config.medium_window_seconds)

        # Stillness tracking
        self._stillness_start: Optional[datetime] = None
        self._last_motion_timestamp: Optional[datetime] = None

        # Movement reset detection
        self._prev_activity_level: float = 0.0
        self._movement_reset_detected: bool = False

        # Last sample timestamp for freshness
        self._last_sample_ts: Optional[datetime] = None

    # ---- ingest methods -----------------------------------------------------

    def ingest_motion(
        self,
        timestamp: datetime,
        activity_level: float,
        quality: float = 1.0,
    ) -> None:
        """Ingest a motion/activity sample."""
        if not (self.config.motion_min <= activity_level <= self.config.motion_max):
            return
        if quality < self.config.min_quality:
            return

        sample = TimestampedSample(timestamp=timestamp, value=activity_level, quality=quality)
        self._motion_short.add(sample)
        self._motion_medium.add(sample)
        self._motion_long.add(sample)
        self._last_sample_ts = timestamp

        # Stillness tracking
        if activity_level < self.config.stillness_threshold:
            if self._stillness_start is None:
                self._stillness_start = timestamp
        else:
            # Movement reset: was still, now active
            if (
                self._stillness_start is not None
                and self._prev_activity_level < self.config.stillness_threshold
                and activity_level >= self.config.stillness_threshold * 2
            ):
                self._movement_reset_detected = True
            self._stillness_start = None

        self._prev_activity_level = activity_level
        self._last_motion_timestamp = timestamp

    def ingest_hr(
        self,
        timestamp: datetime,
        hr_bpm: float,
        quality: float = 1.0,
    ) -> None:
        """Ingest a heart-rate sample (bpm). Sanity-checked."""
        if not (self.config.hr_min_bpm <= hr_bpm <= self.config.hr_max_bpm):
            return
        if quality < self.config.min_quality:
            return
        sample = TimestampedSample(timestamp=timestamp, value=hr_bpm, quality=quality)
        self._hr_short.add(sample)
        self._hr_medium.add(sample)
        self._last_sample_ts = timestamp

    def ingest_skin_temp(
        self,
        timestamp: datetime,
        temp_relative: float,
        quality: float = 1.0,
    ) -> None:
        """Ingest a skin-temperature relative-to-baseline sample."""
        if quality < self.config.min_quality:
            return
        sample = TimestampedSample(timestamp=timestamp, value=temp_relative, quality=quality)
        self._temp_medium.add(sample)
        self._last_sample_ts = timestamp

    # ---- extraction ---------------------------------------------------------

    def extract(
        self,
        now: datetime,
        baseline_maturity: float = 0.0,
        hr_baseline_median: float | None = None,
        skin_temp_baseline_median: float | None = None,
    ) -> WatchFeatures:
        """Compute features from the current rolling windows."""
        features = WatchFeatures()

        # --- Motion features ---
        motion_vals = self._motion_medium.values(self.config.min_quality)
        motion_short_vals = self._motion_short.values(self.config.min_quality)

        if motion_vals:
            features.motion_intensity = sum(motion_vals) / len(motion_vals)
            features.activity_level = features.motion_intensity
            features.activity_confidence = min(
                1.0,
                self._motion_medium.coverage(self.config.expected_sample_interval_seconds),
            )
            if len(motion_vals) >= 2:
                mean = features.motion_intensity
                variance = sum((v - mean) ** 2 for v in motion_vals) / len(motion_vals)
                features.motion_variability = min(1.0, math.sqrt(variance))
        else:
            features.activity_confidence = 0.0

        # Stillness duration
        if self._stillness_start is not None:
            features.stillness_duration_minutes = (
                now - self._stillness_start
            ).total_seconds() / 60.0
        else:
            features.stillness_duration_minutes = 0.0

        # Movement reset (one-shot, cleared after extraction)
        features.movement_reset_detected = self._movement_reset_detected
        self._movement_reset_detected = False

        # --- HR features ---
        hr_vals = self._hr_medium.values(self.config.min_quality)
        hr_quality = self._hr_medium.mean_quality()
        features.hr_signal_quality = hr_quality

        if hr_vals and hr_quality > 0.0:
            hr_mean = sum(hr_vals) / len(hr_vals)
            # Trend from short vs. medium window
            hr_short_vals = self._hr_short.values(self.config.min_quality)
            if hr_short_vals and len(hr_vals) >= 3:
                hr_short_mean = sum(hr_short_vals) / len(hr_short_vals)
                diff = hr_short_mean - hr_mean
                if diff > 3.0:
                    features.hr_trend = "rising"
                elif diff < -3.0:
                    features.hr_trend = "falling"
                else:
                    features.hr_trend = "stable"
            else:
                features.hr_trend = "stable"

            # Relative to baseline (only when mature)
            if baseline_maturity >= 0.3 and hr_baseline_median is not None:
                features.hr_relative_to_baseline = hr_mean - hr_baseline_median
        else:
            features.hr_trend = "unavailable"

        # --- Skin temp features ---
        temp_vals = self._temp_medium.values(self.config.min_quality)
        temp_quality = self._temp_medium.mean_quality()
        features.skin_temp_signal_quality = temp_quality

        if temp_vals and temp_quality > 0.0:
            temp_mean = sum(temp_vals) / len(temp_vals)
            if len(temp_vals) >= 3:
                if temp_mean > 0.15:
                    features.skin_temp_trend = "rising"
                elif temp_mean < -0.15:
                    features.skin_temp_trend = "falling"
                else:
                    features.skin_temp_trend = "stable"
            else:
                features.skin_temp_trend = "stable"

            if baseline_maturity >= 0.3 and skin_temp_baseline_median is not None:
                features.skin_temp_relative_to_baseline = temp_mean - skin_temp_baseline_median
        else:
            features.skin_temp_trend = "unavailable"

        # --- Data quality ---
        motion_coverage = self._motion_medium.coverage(
            self.config.expected_sample_interval_seconds
        )
        features.sample_coverage = motion_coverage
        # missingness_ratio: only meaningful when we have some data to measure against
        features.missingness_ratio = max(0.0, 1.0 - motion_coverage) if motion_coverage > 0.0 else 0.0

        # Confidence: combination of coverage, motion quality, and HR quality
        features.confidence_score = min(
            1.0,
            (motion_coverage * 0.6 + hr_quality * 0.4)
            if hr_vals
            else motion_coverage * 0.8,
        )

        # Signal freshness
        if self._last_sample_ts is not None:
            features.signal_freshness_ms = int(
                (now - self._last_sample_ts).total_seconds() * 1000
            )
        else:
            features.signal_freshness_ms = 999_999

        return features

    def clear(self) -> None:
        """Clear all buffers (session reset)."""
        self._motion_short.clear()
        self._motion_medium.clear()
        self._motion_long.clear()
        self._hr_short.clear()
        self._hr_medium.clear()
        self._temp_medium.clear()
        self._stillness_start = None
        self._last_motion_timestamp = None
        self._prev_activity_level = 0.0
        self._movement_reset_detected = False
        self._last_sample_ts = None
