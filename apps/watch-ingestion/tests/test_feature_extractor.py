import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from feature_extractor import WatchFeatureExtractor  # noqa: E402
from watch_types import SignalQuality, WatchSample  # noqa: E402

DEVICE_ID = "watch-wrd6100-test"


def make_sample(ts, accel, hr=None, hr_quality=SignalQuality.UNAVAILABLE, skin_temp=None,
                 connected=True, ambient_lux=None, battery_pct=None):
    return WatchSample(
        device_id=DEVICE_ID,
        timestamp=ts,
        connected=connected,
        accel_magnitude=accel,
        hr_bpm=hr,
        hr_quality=hr_quality,
        skin_temp_c=skin_temp,
        ambient_lux=ambient_lux,
        battery_pct=battery_pct,
    )


class WatchFeatureExtractorTests(unittest.TestCase):
    def test_no_forbidden_fields_on_frame(self):
        extractor = WatchFeatureExtractor()
        frame = extractor.process(make_sample("2026-08-03T09:00:00Z", 0.1))
        field_names = set(frame.__dataclass_fields__.keys())
        forbidden_substrings = ["anxious", "panic", "stress", "risk", "emotion", "diagnos"]
        for field_name in field_names:
            lowered = field_name.lower()
            for bad in forbidden_substrings:
                self.assertNotIn(bad, lowered, f"forbidden concept leaked into field {field_name}")

    def test_disconnected_sample_yields_zero_confidence(self):
        extractor = WatchFeatureExtractor()
        frame = extractor.process(make_sample("2026-08-03T09:00:00Z", 0.1, connected=False))
        self.assertFalse(frame.watch_connected)
        self.assertEqual(frame.confidence_score, 0.0)

    def test_stillness_accumulates_across_still_samples(self):
        extractor = WatchFeatureExtractor()
        extractor.process(make_sample("2026-08-03T09:00:00Z", 0.01))
        frame = extractor.process(make_sample("2026-08-03T09:02:00Z", 0.01))
        self.assertGreater(frame.stillness_duration_minutes, 0)
        self.assertAlmostEqual(frame.stillness_duration_minutes, 2.0, places=1)

    def test_movement_after_stillness_resets_and_flags(self):
        extractor = WatchFeatureExtractor()
        extractor.process(make_sample("2026-08-03T09:00:00Z", 0.01))
        extractor.process(make_sample("2026-08-03T09:01:00Z", 0.01))
        frame = extractor.process(make_sample("2026-08-03T09:02:00Z", 0.5))
        self.assertTrue(frame.movement_reset_detected)
        self.assertEqual(frame.stillness_duration_minutes, 0.0)

    def test_motion_variability_zero_for_constant_motion(self):
        extractor = WatchFeatureExtractor()
        for i in range(5):
            frame = extractor.process(make_sample(f"2026-08-03T09:0{i}:00Z", 0.2))
        self.assertEqual(frame.motion_variability, 0.0)

    def test_hr_trend_unavailable_without_hr_sample(self):
        extractor = WatchFeatureExtractor()
        frame = extractor.process(make_sample("2026-08-03T09:00:00Z", 0.1, hr=None))
        self.assertEqual(frame.hr_trend.value, "unavailable")

    def test_hr_trend_available_after_enough_hr_samples(self):
        extractor = WatchFeatureExtractor()
        frame = None
        for i, hr in enumerate([70.0, 70.0, 70.0, 70.0, 95.0]):
            frame = extractor.process(
                make_sample(f"2026-08-03T09:0{i}:00Z", 0.1, hr=hr, hr_quality=SignalQuality.GOOD)
            )
        self.assertEqual(frame.hr_trend.value, "rising")
        self.assertEqual(frame.hr_relative_to_baseline.value, "above_baseline")
        self.assertEqual(frame.hr_signal_quality.value, "good")

    def test_ambient_light_and_battery_passthrough(self):
        extractor = WatchFeatureExtractor()
        frame = extractor.process(
            make_sample("2026-08-03T09:00:00Z", 0.1, ambient_lux=120.0, battery_pct=88.0)
        )
        self.assertEqual(frame.ambient_light_level, 120.0)
        self.assertEqual(frame.battery_level_if_available, 88.0)


if __name__ == "__main__":
    unittest.main()
