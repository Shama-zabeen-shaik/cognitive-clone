import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from exporter import to_feature_frame_payload, to_sensor_events  # noqa: E402
from feature_extractor import WatchFeatureExtractor  # noqa: E402
from watch_types import WatchSample  # noqa: E402

DEVICE_ID = "watch-wrd6100-test"


class ExporterTests(unittest.TestCase):
    def setUp(self):
        self.extractor = WatchFeatureExtractor()
        self.frame = self.extractor.process(
            WatchSample(
                device_id=DEVICE_ID,
                timestamp="2026-08-03T09:00:00Z",
                connected=True,
                accel_magnitude=0.1,
                hr_bpm=70.0,
                skin_temp_c=33.0,
                ambient_lux=100.0,
                battery_pct=90.0,
            )
        )

    def test_feature_frame_payload_has_required_schema_fields(self):
        payload = to_feature_frame_payload(self.frame)
        for required_field in ("device_id", "timestamp", "activity_level", "stillness_duration_s"):
            self.assertIn(required_field, payload)
        self.assertEqual(payload["device_id"], DEVICE_ID)

    def test_feature_frame_payload_json_serializable(self):
        import json

        payload = to_feature_frame_payload(self.frame)
        json.dumps(payload)  # raises if any enum/dataclass leaked through unconverted

    def test_sensor_events_only_numeric_signals(self):
        events = to_sensor_events(self.frame)
        self.assertTrue(len(events) > 0)
        for event in events:
            self.assertIsInstance(event["value"], float)
            self.assertEqual(event["device_id"], DEVICE_ID)
            self.assertEqual(set(event.keys()), {"device_id", "timestamp", "signal_type", "value"})

    def test_sensor_events_omit_none_optional_fields(self):
        extractor = WatchFeatureExtractor()
        frame = extractor.process(
            WatchSample(
                device_id=DEVICE_ID,
                timestamp="2026-08-03T09:00:00Z",
                connected=True,
                accel_magnitude=0.1,
            )
        )
        events = to_sensor_events(frame)
        signal_types = {event["signal_type"] for event in events}
        self.assertNotIn("ambient_light_level", signal_types)
        self.assertNotIn("battery_level_if_available", signal_types)


if __name__ == "__main__":
    unittest.main()
