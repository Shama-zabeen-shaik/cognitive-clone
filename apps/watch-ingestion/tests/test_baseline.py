import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from baseline import RollingBaseline, WatchBaselineTracker  # noqa: E402
from watch_types import BaselineRelation, TrendDirection  # noqa: E402


class RollingBaselineTests(unittest.TestCase):
    def test_unavailable_before_min_samples(self):
        baseline = RollingBaseline(min_samples_for_trend=4)
        baseline.update(70.0)
        baseline.update(71.0)
        self.assertEqual(baseline.trend(), TrendDirection.UNAVAILABLE)
        self.assertEqual(baseline.relative_to_baseline(), BaselineRelation.UNAVAILABLE)

    def test_stable_when_near_mean(self):
        baseline = RollingBaseline(min_samples_for_trend=3)
        for value in (70.0, 70.0, 70.0, 70.5):
            baseline.update(value)
        self.assertEqual(baseline.trend(), TrendDirection.STABLE)
        self.assertEqual(baseline.relative_to_baseline(), BaselineRelation.NEAR_BASELINE)

    def test_rising_above_band(self):
        baseline = RollingBaseline(min_samples_for_trend=3)
        for value in (70.0, 70.0, 70.0, 90.0):
            baseline.update(value)
        self.assertEqual(baseline.trend(), TrendDirection.RISING)
        self.assertEqual(baseline.relative_to_baseline(), BaselineRelation.ABOVE_BASELINE)

    def test_falling_below_band(self):
        baseline = RollingBaseline(min_samples_for_trend=3)
        for value in (70.0, 70.0, 70.0, 50.0):
            baseline.update(value)
        self.assertEqual(baseline.trend(), TrendDirection.FALLING)
        self.assertEqual(baseline.relative_to_baseline(), BaselineRelation.BELOW_BASELINE)

    def test_none_values_ignored(self):
        baseline = RollingBaseline(min_samples_for_trend=2)
        baseline.update(None)
        baseline.update(70.0)
        baseline.update(None)
        baseline.update(70.0)
        self.assertTrue(baseline.has_enough_data)


class WatchBaselineTrackerTests(unittest.TestCase):
    def test_tracks_hr_and_skin_temp_independently(self):
        tracker = WatchBaselineTracker(window_size=5)
        tracker.update(hr_bpm=70.0, skin_temp_c=None)
        tracker.update(hr_bpm=70.0, skin_temp_c=33.0)
        self.assertEqual(len(tracker.hr._window), 2)
        self.assertEqual(len(tracker.skin_temp._window), 1)


if __name__ == "__main__":
    unittest.main()
