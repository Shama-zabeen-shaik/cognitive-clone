"""Generic time-window aggregation for raw per-signal event streams.

Used by the real-time inference path (app/services/live_state.py) to turn a
rolling buffer of LiveSignalEvent readings for one signal_type into the
aggregations required by the CLAUDE spec: mean, std, min, max, median,
latest, slope, percentage-above-threshold, missing-value ratio. Training
datasets loaded through the dataset adapters are already windowed at the
source (public datasets and the synthetic generator emit one row per
window), so this module is not on the CSV training path — see
docs/ml-workflow.md, "From raw events to canonical rows".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

AGGREGATIONS = ("mean", "std", "min", "max", "median", "latest", "slope", "pct_above_threshold", "missing_ratio")


@dataclass
class Sample:
    timestamp: datetime
    value: float


def compute_aggregations(
    samples: list[Sample],
    *,
    expected_sample_count: int | None = None,
    threshold: float | None = None,
) -> dict[str, float]:
    """Compute the full aggregation set for one signal's samples within a window.

    `expected_sample_count` (e.g. the nominal sampling rate * window size)
    is used for `missing_ratio`; if omitted, missing_ratio is 0 when any
    samples are present and 1.0 when none are.
    """
    if not samples:
        return {
            "mean": float("nan"),
            "std": float("nan"),
            "min": float("nan"),
            "max": float("nan"),
            "median": float("nan"),
            "latest": float("nan"),
            "slope": float("nan"),
            "pct_above_threshold": float("nan"),
            "missing_ratio": 1.0,
        }

    ordered = sorted(samples, key=lambda s: s.timestamp)
    values = np.array([s.value for s in ordered], dtype=float)
    t0 = ordered[0].timestamp.timestamp()
    times = np.array([s.timestamp.timestamp() - t0 for s in ordered], dtype=float)

    if len(values) >= 2 and np.ptp(times) > 0:
        slope = float(np.polyfit(times, values, 1)[0])
    else:
        slope = 0.0

    pct_above = float("nan")
    if threshold is not None:
        pct_above = float((values > threshold).mean())

    missing_ratio = 0.0
    if expected_sample_count and expected_sample_count > 0:
        missing_ratio = float(max(0.0, 1.0 - len(values) / expected_sample_count))

    return {
        "mean": float(values.mean()),
        "std": float(values.std(ddof=0)) if len(values) > 1 else 0.0,
        "min": float(values.min()),
        "max": float(values.max()),
        "median": float(np.median(values)),
        "latest": float(ordered[-1].value),
        "slope": slope,
        "pct_above_threshold": pct_above,
        "missing_ratio": missing_ratio,
    }


# Canonical fields that are produced from two aggregations of the same raw
# signal_type rather than a 1:1 "signal_type -> mean" mapping.
DUAL_AGGREGATE_FIELDS: dict[str, dict[str, str]] = {
    "screen_distance_cm": {"mean": "screen_distance_mean_cm", "min": "screen_distance_min_cm"},
}


# Device transports keep their hardware-facing names and units for auditability.
# The live fusion layer also mirrors those samples into the canonical feature
# contract used by training and the product UI. Keeping both representations
# lets the evidence view show exactly what arrived without forcing models to
# understand every device-specific protocol.
CANONICAL_SIGNAL_ALIASES: dict[str, tuple[str, float]] = {
    "distance.mm": ("screen_distance_cm", 0.1),
    "thermo.celsius": ("ambient_temperature_mean_c", 1.0),
    "thermo.humidity": ("ambient_humidity_mean_percent", 1.0),
    "knob.intensity": ("knob_self_report", 0.1),
}

# Environmental readings change slowly and are intentionally deadbanded on the
# Arduino. A quiet room must not look like a missing sensor merely because the
# value remained stable for more than one inference window. These samples are
# held for a bounded period and their age is emitted alongside the value.
HELD_SIGNAL_SECONDS: dict[str, int] = {
    "thermo.celsius": 300,
    "thermo.humidity": 300,
    "ambient_temperature_mean_c": 300,
    "ambient_humidity_mean_percent": 300,
    "knob.intensity": 300,
    "knob_self_report": 300,
}


@dataclass
class WindowConfig:
    size_seconds: int = 60
    stride_seconds: int = 30


@dataclass
class SignalWindowBuffer:
    """Rolling per-signal-type buffer feeding the live inference path.

    `ingest()` is called for every LiveSignalEvent; `flush(now)` drops
    samples older than the window and returns the current canonical feature
    dict for whatever signal_types have been seen.
    """

    config: WindowConfig = field(default_factory=WindowConfig)
    _buffers: dict[str, list[Sample]] = field(default_factory=dict)
    _last_samples: dict[str, Sample] = field(default_factory=dict)

    def ingest(self, signal_type: str, timestamp: datetime, value: float) -> None:
        sample = Sample(timestamp, value)
        self._buffers.setdefault(signal_type, []).append(sample)
        self._last_samples[signal_type] = sample

        alias = CANONICAL_SIGNAL_ALIASES.get(signal_type)
        if alias is not None:
            canonical_name, scale = alias
            canonical_sample = Sample(timestamp, value * scale)
            self._buffers.setdefault(canonical_name, []).append(canonical_sample)
            self._last_samples[canonical_name] = canonical_sample

    def _prune(self, signal_type: str, now: datetime) -> None:
        cutoff = now.timestamp() - self.config.size_seconds
        self._buffers[signal_type] = [s for s in self._buffers[signal_type] if s.timestamp.timestamp() >= cutoff]

    def flush(self, now: datetime) -> dict[str, float]:
        row: dict[str, float] = {}
        for signal_type in list(self._buffers.keys()):
            self._prune(signal_type, now)
            samples = self._buffers[signal_type]
            age_seconds = None
            if not samples and signal_type in HELD_SIGNAL_SECONDS:
                last = self._last_samples.get(signal_type)
                if last is not None:
                    age_seconds = max(0.0, now.timestamp() - last.timestamp.timestamp())
                    if age_seconds <= HELD_SIGNAL_SECONDS[signal_type]:
                        samples = [last]

            agg = compute_aggregations(samples)
            if signal_type in DUAL_AGGREGATE_FIELDS:
                for agg_name, canonical_name in DUAL_AGGREGATE_FIELDS[signal_type].items():
                    row[canonical_name] = agg[agg_name]
            else:
                row[signal_type] = agg["mean"]
            row[f"{signal_type}__missing_ratio"] = agg["missing_ratio"]
            if age_seconds is not None and samples:
                row[f"{signal_type}__age_seconds"] = age_seconds
        return row
