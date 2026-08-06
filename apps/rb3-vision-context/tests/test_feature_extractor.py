"""Tests for the RB3 rolling feature extractor."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from feature_extractor import FeatureExtractor, FeatureExtractorConfig, RollingWindowBuffer, TimestampedSample


def _now():
    return datetime.now(timezone.utc)


class TestRollingWindowBuffer:
    def test_add_and_evict(self):
        buf = RollingWindowBuffer(window_seconds=10.0)
        t0 = _now()
        buf.add(TimestampedSample(t0, 1.0))
        buf.add(TimestampedSample(t0 + timedelta(seconds=5), 2.0))
        buf.add(TimestampedSample(t0 + timedelta(seconds=15), 3.0))
        # First sample should have been evicted (outside 10s window from t0+15)
        assert buf.count() == 2
        assert buf.values() == [2.0, 3.0]

    def test_coverage_zero_with_no_data(self):
        buf = RollingWindowBuffer(window_seconds=10.0)
        assert buf.coverage(5.0) == 0.0

    def test_coverage_full_with_dense_data(self):
        buf = RollingWindowBuffer(window_seconds=60.0)
        t0 = _now()
        for i in range(12):
            buf.add(TimestampedSample(t0 + timedelta(seconds=i * 5), 1.0))
        coverage = buf.coverage(5.0)
        assert coverage > 0.9


class TestFeatureExtractorIngest:
    def test_ingest_and_extract_basic(self):
        extractor = FeatureExtractor(FeatureExtractorConfig(expected_sample_interval_seconds=5.0))
        t0 = _now()
        for i in range(10):
            extractor.ingest(
                t0 + timedelta(seconds=i * 5),
                ambient_lux=300.0,
                motion_load=0.1,
                presence_detected=True,
                person_present_ratio=0.9,
                slouch_score=0.2,
                head_forward_score=0.15,
                restlessness_score=0.1,
                quality=0.9,
            )
        features = extractor.extract(t0 + timedelta(seconds=50))
        assert features.ambient_lux == 300.0
        assert features.motion_load == 0.1
        assert features.person_present_ratio == 0.9
        assert features.slouch_score_mean == 0.2
        assert features.confidence_score > 0.0

    def test_extract_with_no_data_returns_defaults(self):
        extractor = FeatureExtractor()
        features = extractor.extract(_now())
        assert features.ambient_lux == 0.0
        assert features.confidence_score == 0.0
        assert features.signal_freshness_ms == 999_999

    def test_low_quality_samples_rejected(self):
        extractor = FeatureExtractor(FeatureExtractorConfig(min_quality=0.5))
        t0 = _now()
        extractor.ingest(
            t0, ambient_lux=300.0, motion_load=0.1, presence_detected=True,
            person_present_ratio=0.9, slouch_score=0.2, head_forward_score=0.1,
            restlessness_score=0.1, quality=0.1,
        )
        features = extractor.extract(t0)
        assert features.ambient_lux == 0.0

    def test_away_from_desk_ratio_complements_presence(self):
        extractor = FeatureExtractor()
        t0 = _now()
        for i in range(5):
            extractor.ingest(
                t0 + timedelta(seconds=i * 5), ambient_lux=300.0, motion_load=0.0,
                presence_detected=False, person_present_ratio=0.1,
                slouch_score=0.0, head_forward_score=0.0, restlessness_score=0.0,
                quality=0.9,
            )
        features = extractor.extract(t0 + timedelta(seconds=25))
        assert features.away_from_desk_ratio > 0.5

    def test_posture_variability_computed_with_multiple_samples(self):
        extractor = FeatureExtractor()
        t0 = _now()
        for i, score in enumerate([0.1, 0.5, 0.2, 0.6, 0.15]):
            extractor.ingest(
                t0 + timedelta(seconds=i * 5), ambient_lux=300.0, motion_load=0.1,
                presence_detected=True, person_present_ratio=0.9,
                slouch_score=score, head_forward_score=0.1, restlessness_score=0.1,
                quality=0.9,
            )
        features = extractor.extract(t0 + timedelta(seconds=25))
        assert features.posture_variability > 0.0

    def test_clear_resets_all_buffers(self):
        extractor = FeatureExtractor()
        t0 = _now()
        extractor.ingest(
            t0, ambient_lux=300.0, motion_load=0.1, presence_detected=True,
            person_present_ratio=0.9, slouch_score=0.2, head_forward_score=0.1,
            restlessness_score=0.1, quality=0.9,
        )
        extractor.clear()
        features = extractor.extract(t0)
        assert features.ambient_lux == 0.0
        assert features.signal_freshness_ms == 999_999
