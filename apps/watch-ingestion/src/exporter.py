"""Exports `WatchFeatureFrame`s as wire payloads.

Two output shapes, both schema-conformant:
- `to_feature_frame_payload` — one dict per frame, matching
  `shared/schemas/watch_feature_frame.schema.json`, for the
  `sensor.watch.feature_frame` topic (see
  `shared/protocol/websocket-events.md`).
- `to_sensor_events` — one `SensorEvent`-shaped dict per *numeric*
  signal in the frame, matching
  `shared/schemas/sensor_event.schema.json`. That schema's `value` is
  a plain number, so only the frame's numeric fields are exportable
  this way; categorical fields (trend/quality/connected) only appear
  in the feature-frame payload. See
  `../docs/integration-contract.md` for the full mapping.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from watch_types import WatchFeatureFrame

_NUMERIC_SIGNAL_FIELDS = (
    "activity_level",
    "motion_variability",
    "stillness_duration_minutes",
    "confidence_score",
    "ambient_light_level",
    "battery_level_if_available",
)


def to_feature_frame_payload(frame: WatchFeatureFrame) -> Dict[str, Any]:
    """Serialize a frame to the `watch_feature_frame` schema shape.

    Note the shared schema (Phase 1) only has slots for `hr_trend` /
    `skin_temp_trend` plus the core motion fields; this adds the
    richer Prompt-5 field set alongside it so downstream consumers
    written against either version keep working.
    """
    return {
        "device_id": frame.device_id,
        "timestamp": frame.timestamp,
        "watch_connected": frame.watch_connected,
        "activity_level": frame.activity_level,
        "stillness_duration_s": round(frame.stillness_duration_minutes * 60.0, 2),
        "stillness_duration_minutes": frame.stillness_duration_minutes,
        "motion_variability": frame.motion_variability,
        "movement_reset_detected": frame.movement_reset_detected,
        "confidence_score": frame.confidence_score,
        "hr_trend": frame.hr_trend.value,
        "hr_relative_to_baseline": frame.hr_relative_to_baseline.value,
        "hr_signal_quality": frame.hr_signal_quality.value,
        "skin_temp_trend": frame.skin_temp_trend.value,
        "skin_temp_relative_to_baseline": frame.skin_temp_relative_to_baseline.value,
        "ambient_light_level": frame.ambient_light_level,
        "battery_level_if_available": frame.battery_level_if_available,
    }


def to_sensor_events(frame: WatchFeatureFrame) -> List[Dict[str, Any]]:
    """Flatten a frame's numeric fields into `SensorEvent`-shaped dicts."""
    events: List[Dict[str, Any]] = []
    for field_name in _NUMERIC_SIGNAL_FIELDS:
        value: Optional[float] = getattr(frame, field_name)
        if value is None:
            continue
        events.append(
            {
                "device_id": frame.device_id,
                "timestamp": frame.timestamp,
                "signal_type": field_name,
                "value": float(value),
            }
        )
    return events
