"""Shared data types for the WRD6100 watch ingestion pipeline.

Both the mock adapter and the future real adapter emit `WatchSample`
objects through the same `WatchAdapter` interface, so the feature
extractor never needs to know which one is behind it.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass
from enum import Enum
from typing import Iterator, Optional


class SignalQuality(str, Enum):
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    UNAVAILABLE = "unavailable"


class TrendDirection(str, Enum):
    RISING = "rising"
    FALLING = "falling"
    STABLE = "stable"
    UNAVAILABLE = "unavailable"


class BaselineRelation(str, Enum):
    ABOVE_BASELINE = "above_baseline"
    BELOW_BASELINE = "below_baseline"
    NEAR_BASELINE = "near_baseline"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class WatchSample:
    """One sample as handed to the pipeline by an adapter.

    This is the contract both `MockWatchAdapter` and the future real
    WRD6100 adapter must produce. Fields a given hardware/SDK
    combination cannot supply are `None` rather than fabricated.
    """

    device_id: str
    timestamp: str  # ISO 8601 UTC
    connected: bool
    accel_magnitude: float  # unitless motion magnitude, 0 = still
    hr_bpm: Optional[float] = None
    hr_quality: SignalQuality = SignalQuality.UNAVAILABLE
    skin_temp_c: Optional[float] = None
    ambient_lux: Optional[float] = None
    battery_pct: Optional[float] = None


@dataclass(frozen=True)
class WatchFeatureFrame:
    """Derived, non-medical body/activity feature frame.

    Field set matches `shared/schemas/watch_feature_frame.schema.json`
    and the allowed-outputs list in
    `apps/watch-ingestion/docs/integration-contract.md`. No field here
    expresses a diagnosis, emotional state, or risk judgment.
    """

    device_id: str
    timestamp: str
    watch_connected: bool
    activity_level: float
    motion_variability: float
    stillness_duration_minutes: float
    movement_reset_detected: bool
    confidence_score: float
    hr_trend: TrendDirection = TrendDirection.UNAVAILABLE
    hr_relative_to_baseline: BaselineRelation = BaselineRelation.UNAVAILABLE
    hr_signal_quality: SignalQuality = SignalQuality.UNAVAILABLE
    skin_temp_trend: TrendDirection = TrendDirection.UNAVAILABLE
    skin_temp_relative_to_baseline: BaselineRelation = BaselineRelation.UNAVAILABLE
    ambient_light_level: Optional[float] = None
    battery_level_if_available: Optional[float] = None


class WatchAdapter(abc.ABC):
    """Interface both the mock and real WRD6100 adapters implement."""

    @abc.abstractmethod
    def connect(self) -> None:
        ...

    @abc.abstractmethod
    def disconnect(self) -> None:
        ...

    @property
    @abc.abstractmethod
    def is_connected(self) -> bool:
        ...

    @abc.abstractmethod
    def read_samples(self) -> Iterator[WatchSample]:
        """Yield `WatchSample`s for as long as the adapter is connected."""
