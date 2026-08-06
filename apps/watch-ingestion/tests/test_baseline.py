"""Tests for the baseline engine."""

from __future__ import annotations

import pytest
from baseline import BaselineConfig, BaselineEngine


def make_engine(min_samples: int = 5, full_samples: int = 20) -> BaselineEngine:
    return BaselineEngine(BaselineConfig(
        min_samples_for_maturity=min_samples,
        full_maturity_samples=full_samples,
        hr_window=30,
        motion_window=30,
        ewma_alpha=0.2,
    ))


class TestBaselineMaturity:
    def test_zero_maturity_initially(self):
        engine = make_engine()
        assert engine.maturity == 0.0

    def test_maturity_increases_with_samples(self):
        engine = make_engine(min_samples=5, full_samples=20)
        for i in range(10):
            engine.update_hr(70.0 + i * 0.1, quality=0.9, watch_worn=True)
        assert engine.maturity > 0.0
        assert engine.maturity <= 1.0

    def test_full_maturity_at_threshold(self):
        engine = make_engine(min_samples=5, full_samples=20)
        for i in range(25):
            engine.update_hr(70.0, quality=0.9, watch_worn=True)
            engine.update_motion(0.3, quality=0.9, watch_worn=True)
        assert engine.maturity == 1.0


class TestBaselineFreezeRules:
    def test_no_update_when_frozen(self):
        engine = make_engine()
        engine.freeze("intervention_active")
        engine.update_hr(70.0, quality=0.9, watch_worn=True)
        assert engine._hr.sample_count == 0

    def test_no_update_when_not_worn(self):
        engine = make_engine()
        engine.update_hr(70.0, quality=0.9, watch_worn=False)
        assert engine._hr.sample_count == 0

    def test_no_update_during_intervention(self):
        engine = make_engine()
        engine.update_hr(70.0, quality=0.9, watch_worn=True, intervention_active=True)
        assert engine._hr.sample_count == 0

    def test_no_update_poor_quality(self):
        engine = make_engine()
        engine.update_hr(70.0, quality=0.1, watch_worn=True)
        assert engine._hr.sample_count == 0

    def test_unfreeze_resumes_updates(self):
        engine = make_engine()
        engine.freeze("test")
        engine.update_hr(70.0, quality=0.9, watch_worn=True)
        assert engine._hr.sample_count == 0
        engine.unfreeze()
        engine.update_hr(70.0, quality=0.9, watch_worn=True)
        assert engine._hr.sample_count == 1


class TestBaselineOutlierRejection:
    def test_outlier_rejected_after_maturity(self):
        engine = make_engine(min_samples=5, full_samples=20)
        # Build baseline with some variability so MAD > 0
        import random
        rng = random.Random(42)
        for _ in range(10):
            engine.update_hr(70.0 + rng.uniform(-2, 2), quality=0.9, watch_worn=True)
        count_before = engine._hr.sample_count
        # Extreme outlier (200 bpm is many MADs from 70)
        engine.update_hr(200.0, quality=0.9, watch_worn=True)
        assert engine._hr.sample_count == count_before  # rejected

    def test_normal_value_accepted(self):
        engine = make_engine(min_samples=5, full_samples=20)
        for _ in range(10):
            engine.update_hr(70.0, quality=0.9, watch_worn=True)
        count_before = engine._hr.sample_count
        engine.update_hr(72.0, quality=0.9, watch_worn=True)
        assert engine._hr.sample_count == count_before + 1


class TestBaselineRelativeFeatures:
    def test_none_before_maturity(self):
        engine = make_engine(min_samples=10)
        for _ in range(5):
            engine.update_hr(70.0, quality=0.9, watch_worn=True)
        assert engine.hr_relative_to_baseline(75.0) is None

    def test_relative_value_after_maturity(self):
        engine = make_engine(min_samples=5, full_samples=20)
        for _ in range(10):
            engine.update_hr(70.0, quality=0.9, watch_worn=True)
        rel = engine.hr_relative_to_baseline(75.0)
        assert rel is not None
        assert abs(rel - 5.0) < 1.0  # ~5 bpm above baseline

    def test_hr_trend_unavailable_before_maturity(self):
        engine = make_engine(min_samples=10)
        assert engine.hr_trend() == "unavailable"

    def test_hr_trend_stable_at_baseline(self):
        engine = make_engine(min_samples=5, full_samples=20)
        for _ in range(15):
            engine.update_hr(70.0, quality=0.9, watch_worn=True)
        assert engine.hr_trend() == "stable"


class TestBaselineReset:
    def test_reset_clears_all_data(self):
        engine = make_engine()
        for _ in range(10):
            engine.update_hr(70.0, quality=0.9, watch_worn=True)
        engine.reset()
        assert engine._hr.sample_count == 0
        assert engine.maturity == 0.0

    def test_export_metadata_structure(self):
        engine = make_engine()
        meta = engine.export_metadata()
        assert "maturity" in meta
        assert "hr_sample_count" in meta
        assert "is_frozen" in meta
        assert "hr_trend" in meta


class TestBaselineSanityChecks:
    def test_hr_below_min_rejected(self):
        engine = make_engine()
        engine.update_hr(10.0, quality=0.9, watch_worn=True)  # below 30 bpm
        assert engine._hr.sample_count == 0

    def test_hr_above_max_rejected(self):
        engine = make_engine()
        engine.update_hr(250.0, quality=0.9, watch_worn=True)  # above 220 bpm
        assert engine._hr.sample_count == 0

    def test_motion_out_of_range_rejected(self):
        engine = make_engine()
        engine.update_motion(1.5, quality=0.9, watch_worn=True)  # above 1.0
        assert engine._motion.sample_count == 0
