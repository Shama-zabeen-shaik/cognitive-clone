"""Stub for the future real WRD6100 SKU1 DVT1.1 adapter.

Real WRD6100 access is not configured until verified tooling is
available.

This module intentionally does not implement any transport, pairing,
or SDK binding. The WRD6100 companion protocol/SDK has not been
verified against this project, and inventing API calls or a debug
procedure against the "25-63742-P1 PWB Sub Debug Board QRD V5.0"
without verified tooling would risk shipping code that looks
functional but silently does nothing (or fails unsafely) against real
hardware. When real access is verified and documented, implement
`RealWatchAdapter` against the `WatchAdapter` interface in
`watch_types.py` — the rest of the pipeline (`feature_extractor.py`,
`baseline.py`, `exporter.py`) will not need to change.
"""
from __future__ import annotations

from typing import Iterator

from watch_types import WatchAdapter, WatchSample

REAL_ACCESS_NOT_CONFIGURED_MESSAGE = (
    "Real WRD6100 access is not configured until verified tooling is available."
)


class RealWatchAdapterNotConfigured(RuntimeError):
    pass


class RealWatchAdapter(WatchAdapter):
    """Placeholder for the real WRD6100 adapter. Not implemented.

    Every method raises `RealWatchAdapterNotConfigured` rather than
    silently returning empty/mock data, so a caller can't mistake this
    for a working live connection. Use `MockWatchAdapter` (see
    `mock_watch_stream.py`) for all current development and demo use.
    """

    def __init__(self, device_id: str = "watch-wrd6100") -> None:
        self.device_id = device_id
        self._connected = False

    def connect(self) -> None:
        raise RealWatchAdapterNotConfigured(REAL_ACCESS_NOT_CONFIGURED_MESSAGE)

    def disconnect(self) -> None:
        self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    def read_samples(self) -> Iterator[WatchSample]:
        raise RealWatchAdapterNotConfigured(REAL_ACCESS_NOT_CONFIGURED_MESSAGE)
        yield  # pragma: no cover - keeps this a generator function for the interface
