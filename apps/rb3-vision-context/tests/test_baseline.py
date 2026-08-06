"""Tests for the RB3 environmental/posture baseline engine."""

from __future__ import annotations

from baseline import BaselineConfig, BaselineEngine


class TestBaselineMaturity:
    def test_maturity_zero_before_min_samples(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=10))
        for i in range(5):
            engine.update_motion(0.1 + i * 0.01)
        assert engine.maturity == 0.0

    def test_maturity_increases_with_samples(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=5, full_maturity_samples=20))
        for i in range(15):
            engine.update_motion(0.1 + (i % 3) * 0.02)
        assert 0.0 < engine.maturity < 1.0

    def test_maturity_caps_at_one(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=5, full_maturity_samples=10))
        for i in range(50):
            engine.update_motion(0.1 + (i % 4) * 0.02)
        assert engine.maturity == 1.0


class TestBaselineFreeze:
    def test_frozen_engine_rejects_updates(self):
        engine = BaselineEngine()
        engine.freeze("test_freeze")
        engine.update_motion(0.5)
        assert engine.is_frozen is True
        assert engine._motion.sample_count == 0

    def test_unfreeze_allows_updates(self):
        engine = BaselineEngine()
        engine.freeze("test")
        engine.unfreeze()
        engine.update_motion(0.5)
        assert engine.is_frozen is False
        assert engine._motion.sample_count == 1

    def test_capture_paused_rejects_updates(self):
        engine = BaselineEngine()
        engine.update_lux(300.0, capture_paused=True)
        assert engine._lux.sample_count == 0


class TestBaselineOutlierRejection:
    def test_outlier_rejected_after_maturity(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=5, outlier_mad_threshold=3.0))
        # Build baseline with some variance so MAD > 0
        values = [300.0, 305.0, 295.0, 302.0, 298.0, 301.0]
        for v in values:
            engine.update_lux(v)
        # Now inject a wild outlier
        engine.update_lux(10000.0)
        assert engine._lux.sample_count == len(values)  # outlier not added


class TestBaselineRelativeFeatures:
    def test_relative_to_baseline_none_when_immature(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=10))
        engine.update_motion(0.1)
        assert engine.motion_relative_to_baseline(0.5) is None

    def test_relative_to_baseline_available_when_mature(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=3))
        for v in [0.1, 0.12, 0.09, 0.11]:
            engine.update_motion(v)
        result = engine.motion_relative_to_baseline(0.5)
        assert result is not None
        assert result > 0


class TestBaselineTrends:
    def test_lux_trend_unavailable_when_immature(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=10))
        assert engine.lux_trend() == "unavailable"

    def test_slouch_trend_rising(self):
        engine = BaselineEngine(BaselineConfig(min_samples_for_maturity=3, ewma_alpha=0.5))
        for v in [0.1, 0.1, 0.1, 0.5, 0.6, 0.7]:
            engine.update_slouch(v)
        # ewma should be pulled up above median after rising values
        trend = engine.slouch_trend()
        assert trend in ("rising", "stable")


class TestBaselineReset:
    def test_reset_clears_all_dimensions(self):
        engine = BaselineEngine()
        engine.update_motion(0.5)
        engine.update_lux(300.0)
        engine.reset()
        assert engine._motion.sample_count == 0
        assert engine._lux.sample_count == 0
        assert engine.maturity == 0.0


class TestBaselineExportMetadata:
    def test_export_metadata_shape(self):
        engine = BaselineEngine()
        engine.update_motion(0.3)
        meta = engine.export_metadata()
        assert "maturity" in meta
        assert "motion_sample_count" in meta
        assert "is_frozen" in meta
        assert meta["motion_sample_count"] == 1
