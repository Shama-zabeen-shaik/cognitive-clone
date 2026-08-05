import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mock_watch_stream import MockWatchAdapter, default_csv_path  # noqa: E402


class MockWatchAdapterCsvTests(unittest.TestCase):
    def test_read_samples_before_connect_raises(self):
        adapter = MockWatchAdapter(csv_path=default_csv_path())
        with self.assertRaises(RuntimeError):
            list(adapter.read_samples())

    def test_replays_csv_rows(self):
        adapter = MockWatchAdapter(csv_path=default_csv_path())
        adapter.connect()
        self.assertTrue(adapter.is_connected)
        samples = list(adapter.read_samples())
        adapter.disconnect()
        self.assertFalse(adapter.is_connected)
        self.assertGreaterEqual(len(samples), 1)
        self.assertTrue(all(sample.connected for sample in samples))


class MockWatchAdapterProceduralTests(unittest.TestCase):
    def test_generates_requested_sample_count(self):
        adapter = MockWatchAdapter(sample_count=20)
        adapter.connect()
        samples = list(adapter.read_samples())
        self.assertEqual(len(samples), 20)

    def test_procedural_samples_have_increasing_timestamps(self):
        adapter = MockWatchAdapter(sample_count=5)
        adapter.connect()
        samples = list(adapter.read_samples())
        timestamps = [s.timestamp for s in samples]
        self.assertEqual(timestamps, sorted(timestamps))

    def test_battery_drains_over_time(self):
        adapter = MockWatchAdapter(sample_count=10)
        adapter.connect()
        samples = list(adapter.read_samples())
        self.assertLess(samples[-1].battery_pct, samples[0].battery_pct)


if __name__ == "__main__":
    unittest.main()
