# Integration Contract — Watch Ingestion

This is the contract between the watch-ingestion module and the rest
of Seventh Sense (scoring engine, control surface). It defines exactly
what this module is allowed to emit, and what it must never emit,
regardless of what the underlying WRD6100 hardware/SDK can technically
provide.

## Pipeline

```
WatchAdapter (mock or real)
  -> WatchSample
    -> WatchFeatureExtractor (+ WatchBaselineTracker)
      -> WatchFeatureFrame
        -> exporter.to_feature_frame_payload() / to_sensor_events()
          -> sensor.watch.feature_frame topic (see shared/protocol/websocket-events.md)
```

`MockWatchAdapter` (`src/mock_watch_stream.py`) and the future real
adapter (`src/real_watch_adapter_stub.py`) both implement the
`WatchAdapter` interface in `src/watch_types.py` and produce the same
`WatchSample` shape, so nothing downstream needs to know which one is
in use. See `docs/demo-mode-vs-live-mode.md` in the repo root for how
mode switching is intended to be surfaced to the user.

## Allowed derived outputs

These are the only fields `WatchFeatureFrame` may carry, and the only
`signal_type` values `exporter.to_sensor_events()` may emit:

| Field | Type | Notes |
|---|---|---|
| `watch_connected` | bool | |
| `activity_level` | float | Unitless, rolling mean of recent motion magnitude |
| `motion_variability` | float | Unitless, rolling stddev of recent motion magnitude |
| `stillness_duration_minutes` | float | Minutes of continuous stillness up to this frame |
| `movement_reset_detected` | bool | True the frame a motion spike ends a stillness period |
| `hr_trend` | enum | `rising` / `falling` / `stable` / `unavailable` — only if HR channel available |
| `hr_relative_to_baseline` | enum | `above_baseline` / `below_baseline` / `near_baseline` / `unavailable` |
| `hr_signal_quality` | enum | `good` / `fair` / `poor` / `unavailable` |
| `skin_temp_trend` | enum | Same shape as `hr_trend`, only if skin-temp channel available |
| `skin_temp_relative_to_baseline` | enum | Same shape as `hr_relative_to_baseline` |
| `ambient_light_level` | float or null | Only if the watch reports ambient light |
| `battery_level_if_available` | float or null | |
| `confidence_score` | float, 0-1 | Coarse confidence in this frame's derived values |

All baselines are personal/rolling (see `src/baseline.py`) — never a
population norm or clinical reference range.

## Forbidden outputs

This module must never compute, emit, name a field, or log a value
resembling any of:

- `anxious`
- `panic attack`
- `medically stressed`
- `employee risk`
- `emotional instability`
- diagnosis of any kind

There is no code path in `feature_extractor.py` that references stress,
anxiety, emotion, or diagnosis — `tests/test_feature_extractor.py`
asserts this by scanning `WatchFeatureFrame`'s field names for
forbidden substrings. If a future change to the allowed-outputs list
is requested, re-check it against `../../../PRIVACY.md` and
`../../../docs/data-collection-protocol.md` before implementing.

## Wire formats

- `exporter.to_feature_frame_payload(frame)` — dict matching
  `shared/schemas/watch_feature_frame.schema.json` (extended with the
  Prompt-5 field set above), for the `sensor.watch.feature_frame`
  topic.
- `exporter.to_sensor_events(frame)` — list of dicts matching
  `shared/schemas/sensor_event.schema.json`, one per numeric signal in
  the frame (categorical fields like `hr_trend` are not representable
  in `SensorEvent`'s numeric `value` and are only exported via the
  feature-frame payload).

## Real adapter status

`src/real_watch_adapter_stub.py` raises
`RealWatchAdapterNotConfigured("Real WRD6100 access is not configured
until verified tooling is available.")` from every method. Do not
implement real WRD6100 access until the open items in
`docs/hardware-notes.md` are resolved with verified tooling/SDK
documentation.
