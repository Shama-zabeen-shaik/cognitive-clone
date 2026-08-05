"""End-to-end demo: mock WRD6100 stream -> feature frames -> SensorEvent payloads.

Run from the repo root:

    python apps/watch-ingestion/mock/run_demo.py

Prints synthetic watch samples, derived feature frames, and exported
SensorEvent payloads, so the full pipeline can be exercised without
real hardware. See `../docs/device-fallback-plan.md` reference in the
repo-root `docs/device-fallback-plan.md` for why mock mode exists.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from exporter import to_feature_frame_payload, to_sensor_events  # noqa: E402
from feature_extractor import WatchFeatureExtractor  # noqa: E402
from mock_watch_stream import MockWatchAdapter, default_csv_path  # noqa: E402


def run(sample_count: int = 30, use_csv: bool = False) -> None:
    adapter = MockWatchAdapter(csv_path=default_csv_path() if use_csv else None, sample_count=sample_count)
    extractor = WatchFeatureExtractor()

    adapter.connect()
    print(f"-- connected: {adapter.device_id} (mode={'csv' if use_csv else 'procedural'}) --")
    try:
        for sample in adapter.read_samples():
            print("sample:", sample)
            frame = extractor.process(sample)
            frame_payload = to_feature_frame_payload(frame)
            print("feature_frame:", json.dumps(frame_payload))
            for event in to_sensor_events(frame):
                print("sensor_event:", json.dumps(event))
    finally:
        adapter.disconnect()
    print("-- disconnected --")


if __name__ == "__main__":
    run()
