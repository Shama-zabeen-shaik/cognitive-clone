"""Mock WRD6100 sample stream for demo/development use.

Replays the synthetic dataset in
`shared/sample-data/synthetic_watch_stream.csv` (or generates samples
procedurally if no CSV is given) through the same `WatchAdapter`
interface the real adapter will use. See
`apps/watch-ingestion/docs/device-fallback-plan.md` reference in
`docs/device-fallback-plan.md` for why this exists.
"""
from __future__ import annotations

import csv
import math
import os
from typing import Iterator, Optional

from watch_types import SignalQuality, WatchAdapter, WatchSample

DEFAULT_DEVICE_ID = "watch-wrd6100-demo"

_DEFAULT_CSV = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "shared", "sample-data",
    "synthetic_watch_stream.csv",
)


class MockWatchAdapter(WatchAdapter):
    """Deterministic, synthetic stand-in for a real WRD6100 connection.

    Two modes:
    - `csv_path` given: replay rows from that CSV (see
      `shared/sample-data/synthetic_watch_stream.csv` for the expected
      columns).
    - `csv_path` omitted: generate a procedural sine-wave-based motion
      pattern with occasional HR/skin-temp samples, useful for longer
      demo runs than the static CSV allows.
    """

    def __init__(
        self,
        device_id: str = DEFAULT_DEVICE_ID,
        csv_path: Optional[str] = None,
        sample_count: int = 60,
    ) -> None:
        self.device_id = device_id
        self._csv_path = csv_path
        self._sample_count = sample_count
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    def read_samples(self) -> Iterator[WatchSample]:
        if not self._connected:
            raise RuntimeError("MockWatchAdapter.read_samples() called before connect()")
        if self._csv_path is not None:
            yield from self._read_from_csv(self._csv_path)
        else:
            yield from self._generate_procedural()

    def _read_from_csv(self, csv_path: str) -> Iterator[WatchSample]:
        with open(csv_path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                yield WatchSample(
                    device_id=row.get("device_id", self.device_id),
                    timestamp=row["timestamp"],
                    connected=True,
                    accel_magnitude=float(row.get("motion_variability", 0.0)),
                    hr_bpm=None,
                    hr_quality=SignalQuality.UNAVAILABLE,
                    skin_temp_c=None,
                    ambient_lux=None,
                    battery_pct=None,
                )

    def _generate_procedural(self) -> Iterator[WatchSample]:
        base_timestamp_s = 1_722_672_000  # arbitrary fixed epoch anchor, not wall-clock
        for i in range(self._sample_count):
            accel = abs(math.sin(i / 7.0)) * 0.4 + (0.05 if i % 13 == 0 else 0.0)
            hr = 62.0 + 6.0 * math.sin(i / 15.0)
            skin_temp = 33.0 + 0.3 * math.sin(i / 20.0)
            timestamp = _iso_from_offset(base_timestamp_s, i * 5)
            yield WatchSample(
                device_id=self.device_id,
                timestamp=timestamp,
                connected=True,
                accel_magnitude=round(accel, 4),
                hr_bpm=round(hr, 1),
                hr_quality=SignalQuality.GOOD,
                skin_temp_c=round(skin_temp, 2),
                ambient_lux=None,
                battery_pct=max(0.0, 91.0 - i * 0.05),
            )


def _iso_from_offset(base_epoch_s: int, offset_s: int) -> str:
    import datetime

    dt = datetime.datetime.fromtimestamp(base_epoch_s + offset_s, tz=datetime.timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def default_csv_path() -> str:
    return os.path.normpath(_DEFAULT_CSV)


if __name__ == "__main__":
    adapter = MockWatchAdapter(csv_path=default_csv_path())
    adapter.connect()
    for sample in adapter.read_samples():
        print(sample)
    adapter.disconnect()
