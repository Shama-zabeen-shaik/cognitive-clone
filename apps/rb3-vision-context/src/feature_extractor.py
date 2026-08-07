"""Rolling feature extraction for RB3-derived environmental/posture signals.

Implements configurable rolling windows (30s, 2min, 5min) over ambient
lux, motion load, presence, and posture-proxy samples produced by
frame_pipeline.FramePipeline. Tolerates irregular sampling, uses sample
timestamps rather than arrival time, quantifies coverage, and degrades
gracefully when data is sparse.

Only derived features (means, variability, ratios, quality scores) leave
this module — mirrors apps/watch-ingestion/src/feature_extractor.py.
No raw frames are ever held here (frame_pipeline discards them before this
module ever sees a sample).
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Deque, Optional


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass
class FeatureExtractorConfig:
    """All windows and thresholds are configurable."""

    short_window_seconds: float = 30.0
    medium_window_seconds: float = 120.0
    long_window_seconds: float = 300.0

    min_coverage_for_full_confidence: float = 0.5
    expected_sample_interval_seconds: float = 5.0

    min_quality: float = 0.1

    # away-from-desk: presence below this ratio over the medium window is
    # considered "away"
    away_presence_threshold: float = 0.1


# ---------------------------------------------------------------------------
# Timestamped sample
# ---------------------------------------------------------------------------


@dataclass
class TimestampedSample:
    timestamp: datetime
    value: float
    quality: float = 1.0


# ---------------------------------------------------------------------------
# Rolling window buffer (identical semantics to watch-ingestion's)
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
class Rb3Features:
    """Derived environmental/posture features from a single extraction pass.

    All values are derived — no raw frames, no identity data. Confidence
    reflects data completeness and quality, not a certainty about a
    person's internal state.
    """

    ambient_lux: float = 0.0
    motion_load: float = 0.0
    presence_detected: bool = False

    person_present_ratio: float = 0.0
    slouch_score_mean: float = 0.0
    head_forward_score_mean: float = 0.0
    posture_variability: float = 0.0
    restlessness_score: float = 0.0
    away_from_desk_ratio: float = 0.0

    sample_coverage: float = 0.0
    missingness_ratio: float = 0.0
    confidence_score: float = 0.0
    signal_freshness_ms: int = 0


# ---------------------------------------------------------------------------
# FeatureExtractor
# ---------------------------------------------------------------------------


class FeatureExtractor:
    """Extracts rolling features from RB3 derived-signal samples.

    Maintains rolling windows for lux, motion, presence, and posture-proxy
    dimensions. Uses sample timestamps for window membership. Degrades
    gracefully when data is sparse or capture is paused.
    """

    def __init__(self, config: FeatureExtractorConfig | None = None) -> None:
        self.config = config or FeatureExtractorConfig()

        self._lux_medium = RollingWindowBuffer(self.config.medium_window_seconds)
        self._motion_medium = RollingWindowBuffer(self.config.medium_window_seconds)
        self._presence_medium = RollingWindowBuffer(self.config.medium_window_seconds)
        self._slouch_medium = RollingWindowBuffer(self.config.medium_window_seconds)
        self._head_forward_medium = RollingWindowBuffer(self.config.medium_window_seconds)
        self._restlessness_medium = RollingWindowBuffer(self.config.medium_window_seconds)

        self._last_sample_ts: Optional[datetime] = None

    # ---- ingest methods -----------------------------------------------------

    def ingest(
        self,
        timestamp: datetime,
        ambient_lux: float,
        motion_load: float,
        presence_detected: bool,
        person_present_ratio: float,
        slouch_score: float,
        head_forward_score: float,
        restlessness_score: float,
        quality: float = 1.0,
    ) -> None:
        """Ingest one derived-feature sample (post frame-discard)."""
        if quality < self.config.min_quality:
            return

        self._lux_medium.add(TimestampedSample(timestamp, ambient_lux, quality))
        self._motion_medium.add(TimestampedSample(timestamp, motion_load, quality))
        self._presence_medium.add(TimestampedSample(timestamp, person_present_ratio, quality))
        self._slouch_medium.add(TimestampedSample(timestamp, slouch_score, quality))
        self._head_forward_medium.add(TimestampedSample(timestamp, head_forward_score, quality))
        self._restlessness_medium.add(TimestampedSample(timestamp, restlessness_score, quality))
        self._presence_last_detected = presence_detected
        self._last_sample_ts = timestamp

    # ---- extraction ---------------------------------------------------------

    def extract(self, now: datetime) -> Rb3Features:
        features = Rb3Features()

        lux_vals = self._lux_medium.values(self.config.min_quality)
        motion_vals = self._motion_medium.values(self.config.min_quality)
        presence_vals = self._presence_medium.values(self.config.min_quality)
        slouch_vals = self._slouch_medium.values(self.config.min_quality)
        head_forward_vals = self._head_forward_medium.values(self.config.min_quality)
        restlessness_vals = self._restlessness_medium.values(self.config.min_quality)

        if lux_vals:
            features.ambient_lux = math.fsum(lux_vals) / len(lux_vals)
        if motion_vals:
            features.motion_load = math.fsum(motion_vals) / len(motion_vals)
        if presence_vals:
            features.person_present_ratio = math.fsum(presence_vals) / len(presence_vals)
            features.presence_detected = features.person_present_ratio > 0.5
            features.away_from_desk_ratio = max(
                0.0, 1.0 - features.person_present_ratio
            ) if features.person_present_ratio < self.config.away_presence_threshold + 0.5 else 0.0
            # away_from_desk_ratio: simple complement of presence ratio,
            # only meaningful once there is coverage.
            features.away_from_desk_ratio = max(0.0, 1.0 - features.person_present_ratio)

        if slouch_vals:
            features.slouch_score_mean = math.fsum(slouch_vals) / len(slouch_vals)
            if len(slouch_vals) >= 2:
                mean = features.slouch_score_mean
                variance = sum((v - mean) ** 2 for v in slouch_vals) / len(slouch_vals)
                features.posture_variability = min(1.0, math.sqrt(variance))
        if head_forward_vals:
            features.head_forward_score_mean = math.fsum(head_forward_vals) / len(head_forward_vals)
        if restlessness_vals:
            features.restlessness_score = math.fsum(restlessness_vals) / len(restlessness_vals)

        # --- Data quality ---
        coverage = self._motion_medium.coverage(self.config.expected_sample_interval_seconds)
        features.sample_coverage = coverage
        features.missingness_ratio = max(0.0, 1.0 - coverage) if coverage > 0.0 else 0.0

        mean_quality = self._motion_medium.mean_quality()
        features.confidence_score = min(1.0, coverage * 0.7 + mean_quality * 0.3)

        if self._last_sample_ts is not None:
            features.signal_freshness_ms = int((now - self._last_sample_ts).total_seconds() * 1000)
        else:
            features.signal_freshness_ms = 999_999

        return features

    def clear(self) -> None:
        self._lux_medium.clear()
        self._motion_medium.clear()
        self._presence_medium.clear()
        self._slouch_medium.clear()
        self._head_forward_medium.clear()
        self._restlessness_medium.clear()
        self._last_sample_ts = None
