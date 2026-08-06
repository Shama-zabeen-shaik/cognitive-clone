"""Tests for the feature extractor."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pytest
from feature_extractor import FeatureExtractor, FeatureExtractorConfig, TimestampedSample


def ts(offset_seconds: float = 0.0) -> datetime:
    base = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    return base + timedelta(seconds=offset_seconds)


def make_extractor(**kwargs) -> FeatureExtractor:
    return FeatureExtractor(FeatureExtractorConfig(
        short_window_seconds=30.0,
        medium_window_seconds=120.0,
        long_window_seconds=300.0,
        expected_sample_interval_seconds=5.0,
        **kwargs,
    ))


class TestMotionFeatures:
    def test_empty_extractor_returns_zero_activity(self):
        ext = make_extractor()
        features = ext.extract(ts(0))
        assert features.activity_level == 0.0
        assert features.activity_confidence == 0.0

    def test_activity_level_reflects_input(self):
        ext = make_extractor()
        for i in range(10):
            ext.ingest_motion(ts(i * 5), 0.6, quality=0.9)
        features = ext.extract(ts(50))
        assert 0.5 < features.activity_level < 0.7

    def test_motion_variability_nonzero_with_varying_input(self):
        ext = make_extractor()
        for i in range(10):
            val = 0.2 if i % 2 == 0 else 0.8
            ext.ingest_motion(ts(i * 5), val, quality=0.9)
        features = ext.extract(ts(50))
        assert features.motion_variability > 0.0

    def test_motion_variability_zero_with_constant_input(self):
        ext = make_extractor()
        for i in range(10):
            ext.ingest_motion(ts(i * 5), 0.5, quality=0.9)
        features = ext.extract(ts(50))
        assert features.motion_variability < 0.01

    def test_out_of_range_motion_rejected(self):
        ext = make_extractor()
        ext.ingest_motion(ts(0), 1.5, quality=0.9)  # > 1.0
        ext.ingest_motion(ts(5), -0.1, quality=0.9)  # < 0.0
        features = ext.extract(ts(10))
        assert features.activity_level == 0.0

    def test_low_quality_motion_rejected(self):
        ext = make_extractor()
        ext.ingest_motion(ts(0), 0.8, quality=0.05)  # below min_quality
        features = ext.extract(ts(5))
        assert features.activity_level == 0.0


class TestStillnessTracking:
    def test_stillness_duration_increases_when_still(self):
        ext = make_extractor(stillness_threshold=0.1)
        for i in range(10):
            ext.ingest_motion(ts(i * 5), 0.02, quality=0.9)  # below threshold
        features = ext.extract(ts(50))
        assert features.stillness_duration_minutes > 0.0

    def test_stillness_resets_on_movement(self):
        ext = make_extractor(stillness_threshold=0.1)
        for i in range(5):
            ext.ingest_motion(ts(i * 5), 0.02, quality=0.9)
        ext.ingest_motion(ts(30), 0.8, quality=0.9)  # movement
        features = ext.extract(ts(35))
        assert features.stillness_duration_minutes == 0.0

    def test_movement_reset_detected(self):
        ext = make_extractor(stillness_threshold=0.1)
        # First be still
        for i in range(5):
            ext.ingest_motion(ts(i * 5), 0.02, quality=0.9)
        # Then move
        ext.ingest_motion(ts(30), 0.8, quality=0.9)
        features = ext.extract(ts(35))
        assert features.movement_reset_detected is True

    def test_movement_reset_one_shot(self):
        ext = make_extractor(stillness_threshold=0.1)
        for i in range(5):
            ext.ingest_motion(ts(i * 5), 0.02, quality=0.9)
        ext.ingest_motion(ts(30), 0.8, quality=0.9)
        ext.extract(ts(35))  # consumes the reset
        features2 = ext.extract(ts(40))
        assert features2.movement_reset_detected is False


class TestHRFeatures:
    def test_hr_unavailable_with_no_data(self):
        ext = make_extractor()
        features = ext.extract(ts(0))
        assert features.hr_trend == "unavailable"
        assert features.hr_signal_quality == 0.0

    def test_hr_trend_stable_with_constant_hr(self):
        ext = make_extractor()
        for i in range(20):
            ext.ingest_hr(ts(i * 5), 70.0, quality=0.9)
        features = ext.extract(ts(100))
        assert features.hr_trend == "stable"
        assert features.hr_signal_quality > 0.0

    def test_hr_trend_rising_with_increasing_hr(self):
        ext = make_extractor()
        # Fill medium window with low HR
        for i in range(20):
            ext.ingest_hr(ts(i * 5), 65.0, quality=0.9)
        # Fill short window with high HR
        for i in range(5):
            ext.ingest_hr(ts(100 + i * 5), 85.0, quality=0.9)
        features = ext.extract(ts(125))
        assert features.hr_trend == "rising"

    def test_hr_out_of_range_rejected(self):
        ext = make_extractor()
        ext.ingest_hr(ts(0), 10.0, quality=0.9)   # below 30
        ext.ingest_hr(ts(5), 250.0, quality=0.9)  # above 220
        features = ext.extract(ts(10))
        assert features.hr_trend == "unavailable"

    def test_hr_relative_to_baseline_when_mature(self):
        ext = make_extractor()
        for i in range(20):
            ext.ingest_hr(ts(i * 5), 70.0, quality=0.9)
        features = ext.extract(ts(100), baseline_maturity=0.5, hr_baseline_median=70.0)
        assert features.hr_relative_to_baseline is not None
        assert abs(features.hr_relative_to_baseline) < 2.0

    def test_hr_relative_none_when_immature(self):
        ext = make_extractor()
        for i in range(5):
            ext.ingest_hr(ts(i * 5), 70.0, quality=0.9)
        features = ext.extract(ts(25), baseline_maturity=0.1, hr_baseline_median=70.0)
        assert features.hr_relative_to_baseline is None


class TestDataQuality:
    def test_coverage_zero_with_no_data(self):
        ext = make_extractor()
        features = ext.extract(ts(0))
        assert features.sample_coverage == 0.0
        # No data → missingness is 0.0 (no window to measure against)
        assert features.missingness_ratio == 0.0

    def test_coverage_increases_with_samples(self):
        ext = make_extractor()
        for i in range(20):
            ext.ingest_motion(ts(i * 5), 0.3, quality=0.9)
        features = ext.extract(ts(100))
        assert features.sample_coverage > 0.0

    def test_signal_freshness_increases_over_time(self):
        ext = make_extractor()
        ext.ingest_motion(ts(0), 0.3, quality=0.9)
        features = ext.extract(ts(60))  # 60s later
        assert features.signal_freshness_ms >= 60_000

    def test_signal_freshness_large_when_no_data(self):
        ext = make_extractor()
        features = ext.extract(ts(0))
        assert features.signal_freshness_ms == 999_999


class TestIrregularSampling:
    def test_tolerates_irregular_intervals(self):
        ext = make_extractor()
        # Irregular intervals
        intervals = [0, 3, 7, 15, 16, 30, 45, 60, 90, 100]
        for t in intervals:
            ext.ingest_motion(ts(t), 0.4, quality=0.9)
        features = ext.extract(ts(100))
        assert features.activity_level > 0.0

    def test_old_samples_evicted_from_window(self):
        ext = make_extractor()
        # Add samples at t=0
        for i in range(5):
            ext.ingest_motion(ts(i), 0.9, quality=0.9)
        # Add samples at t=200 (outside 120s medium window)
        for i in range(5):
            ext.ingest_motion(ts(200 + i), 0.1, quality=0.9)
        features = ext.extract(ts(205))
        # Old high-activity samples should be evicted
        assert features.activity_level < 0.5


class TestClear:
    def test_clear_resets_all_buffers(self):
        ext = make_extractor()
        for i in range(10):
            ext.ingest_motion(ts(i * 5), 0.5, quality=0.9)
            ext.ingest_hr(ts(i * 5), 70.0, quality=0.9)
        ext.clear()
        features = ext.extract(ts(100))
        assert features.activity_level == 0.0
        assert features.hr_trend == "unavailable"
