"""Tests for the privacy-safe frame pipeline (capture -> derive -> discard)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from frame_pipeline import FramePipeline, FramePipelineConfig, SyntheticFrame


class TestSyntheticFrame:
    def test_discard_clears_payload(self):
        frame = SyntheticFrame(
            captured_at=datetime.now(timezone.utc),
            _ambient_lux_raw=300.0,
            _motion_energy_raw=0.5,
            _presence_signal_raw=0.9,
            _posture_proxy_raw=0.3,
        )
        assert frame.is_discarded is False
        frame.discard()
        assert frame.is_discarded is True
        assert frame._ambient_lux_raw == 0.0
        assert frame._motion_energy_raw == 0.0
        assert frame._presence_signal_raw == 0.0
        assert frame._posture_proxy_raw == 0.0


class TestFramePipelineCapture:
    def test_capture_frame_increments_counter(self):
        pipeline = FramePipeline()
        pipeline.capture_frame(300.0, 0.1, 0.9, 0.2)
        assert pipeline.frames_captured == 1

    def test_capture_never_returns_pixel_data(self):
        pipeline = FramePipeline()
        frame = pipeline.capture_frame(300.0, 0.1, 0.9, 0.2)
        assert isinstance(frame, SyntheticFrame)
        assert not hasattr(frame, "pixels")
        assert not hasattr(frame, "image")
        assert not hasattr(frame, "buffer")


class TestFramePipelineDerive:
    def test_derive_features_returns_scalars_only(self):
        pipeline = FramePipeline()
        frame = pipeline.capture_frame(300.0, 0.3, 0.9, 0.4)
        features = pipeline.derive_features(frame)
        assert isinstance(features.ambient_lux, float)
        assert isinstance(features.motion_load, float)
        assert isinstance(features.presence_detected, bool)
        assert isinstance(features.slouch_score, float)

    def test_derive_from_discarded_frame_raises(self):
        pipeline = FramePipeline()
        frame = pipeline.capture_frame(300.0, 0.3, 0.9, 0.4)
        pipeline.discard_frame(frame)
        with pytest.raises(ValueError):
            pipeline.derive_features(frame)

    def test_presence_detected_threshold(self):
        pipeline = FramePipeline()
        frame_present = pipeline.capture_frame(300.0, 0.1, 0.9, 0.2)
        features_present = pipeline.derive_features(frame_present)
        assert features_present.presence_detected is True

        pipeline2 = FramePipeline()
        frame_absent = pipeline2.capture_frame(300.0, 0.1, 0.1, 0.2)
        features_absent = pipeline2.derive_features(frame_absent)
        assert features_absent.presence_detected is False

    def test_confidence_gated_by_presence(self):
        pipeline = FramePipeline()
        frame_present = pipeline.capture_frame(300.0, 0.1, 0.9, 0.2)
        features_present = pipeline.derive_features(frame_present)
        pipeline.discard_frame(frame_present)

        pipeline2 = FramePipeline()
        frame_absent = pipeline2.capture_frame(300.0, 0.1, 0.05, 0.2)
        features_absent = pipeline2.derive_features(frame_absent)

        assert features_present.confidence > features_absent.confidence


class TestFramePipelineDiscard:
    def test_discard_increments_counter(self):
        pipeline = FramePipeline()
        frame = pipeline.capture_frame(300.0, 0.1, 0.9, 0.2)
        pipeline.discard_frame(frame)
        assert pipeline.frames_discarded == 1

    def test_discard_marks_frame(self):
        pipeline = FramePipeline()
        frame = pipeline.capture_frame(300.0, 0.1, 0.9, 0.2)
        pipeline.discard_frame(frame)
        assert frame.is_discarded is True


class TestFramePipelineProcess:
    def test_process_returns_features_and_flags(self):
        pipeline = FramePipeline()
        features, captured, discarded = pipeline.process(300.0, 0.1, 0.9, 0.2)
        assert captured is True
        assert discarded is True
        assert features.ambient_lux > 0

    def test_process_never_leaks_frame_reference(self):
        pipeline = FramePipeline()
        result = pipeline.process(300.0, 0.1, 0.9, 0.2)
        assert len(result) == 3
        for item in result:
            assert not isinstance(item, SyntheticFrame)

    def test_invariant_holds_after_many_ticks(self):
        pipeline = FramePipeline()
        for _ in range(50):
            pipeline.process(300.0, 0.1, 0.9, 0.2)
        assert pipeline.invariant_holds is True
        assert pipeline.frames_captured == 50
        assert pipeline.frames_discarded == 50


class TestLensObstruction:
    def test_low_lux_detected_as_obstructed(self):
        pipeline = FramePipeline(FramePipelineConfig(lens_obstruction_lux_threshold=0.5))
        assert pipeline.detect_lens_obstruction(0.1) is True

    def test_normal_lux_not_obstructed(self):
        pipeline = FramePipeline(FramePipelineConfig(lens_obstruction_lux_threshold=0.5))
        assert pipeline.detect_lens_obstruction(300.0) is False
