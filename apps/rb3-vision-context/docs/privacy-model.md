# RB3 Vision Context — Privacy Model

The RB3 Gen 2 Vision Kit module is architecturally privacy-safe by
construction. This document describes the CAPTURE → DERIVE → DISCARD loop
that every environmental/posture feature must pass through, and the hard
constraints that no code path in this module (mock or, eventually, real)
may violate.

## The loop

```
CAPTURE ENVIRONMENT LOCALLY
        |
        v
DERIVE NON-IDENTIFYING FEATURES ON-DEVICE
        |
        v
DISCARD RAW FRAME
        |
        v
TRANSMIT DERIVED FEATURES ONLY
        |
        v
FUSE WITH PHONE/WATCH/PC/ARDUINO EVIDENCE (backend LiveStateService)
        |
        v
IDENTIFY RISING-LOAD CONTEXT / EXPLAIN CONTRIBUTION / SELECT INTERVENTION
        |
        v
OBSERVE ENVIRONMENT CHANGE / UPDATE ECOSYSTEM IN REAL TIME
```

Implemented in code as `frame_pipeline.FramePipeline`:

1. `capture_frame(...)` → returns a `SyntheticFrame` — a dataclass carrying
   only scalar synthetic sensor-like values (ambient lux, motion energy,
   presence signal, posture-proxy signal). **Never** pixel data, an image
   buffer, or anything that could be decoded back into an image.
2. `derive_features(frame)` → returns `Rb3DerivedFeatures` — plain floats
   and booleans (ambient_lux, motion_load, presence_detected,
   person_present_ratio, slouch_score, head_forward_score,
   restlessness_score, confidence). Raises `ValueError` if called on an
   already-discarded frame (enforces ordering).
3. `discard_frame(frame)` → calls `frame.discard()`, which zeroes every
   field on the `SyntheticFrame` and marks it discarded. Irreversible.
4. `process(...)` composes all three steps and returns **only**
   `(features, frame_captured: bool, frame_discarded: bool)` — it is not
   possible for any caller of `process()` to obtain a `SyntheticFrame`
   reference. Only `capture_frame()` returns one, and every caller in this
   codebase (`mock_rb3_stream.py`) discards it in the same tick it was
   captured.

## Invariant

`FramePipeline.frames_captured == FramePipeline.frames_discarded` must hold
after every tick. This is asserted directly in
`tests/test_frame_pipeline.py::TestFramePipelineProcess::test_invariant_holds_after_many_ticks`.
No exposed API lets a frame outlive the tick it was captured in.

## What is forbidden, and where the constraint is enforced

| Forbidden capability | Where it would have to appear | Why it cannot happen here |
|---|---|---|
| Face recognition / identity matching | `frame_pipeline.py` derive step | `Rb3DerivedFeatures` has no identity field; no face-embedding library is imported anywhere in this package |
| Raw video/image storage | Any persistence layer | `SyntheticFrame` never contains pixel data; nothing is ever written to disk from this package |
| Raw video/image transmission | `transport.py` / `Rb3FeatureEvent` | `Rb3FeatureEvent` (backend schema) has no image/frame field — only scalar derived features |
| Biometric identification | derive step | No biometric template, embedding, or identifier is computed or stored anywhere |
| Employee-surveillance framing | dashboard / docs | Dashboard copy and this doc explicitly disclaim productivity/surveillance framing; see `docs/privacy-and-limitations.md` |
| Emotion/mood inference | derive step | No emotion/expression classifier exists in this package; `posture_proxy_estimation` and `motion_load_estimation` are the only derived scores, and neither claims emotional state |
| Productivity scoring | fusion layer | Cognitive-load/fatigue/focus scores are computed centrally in `LiveStateService` from calibrated classifiers across *all* devices, never from RB3 features alone, and are never framed as "productivity" — see `docs/privacy-and-limitations.md` |

## Capture-pause control

The dashboard exposes a `PAUSE_CAPTURE` / `RESUME_CAPTURE` control command
(`Rb3ControlType`) that a user can trigger at any time. While paused, the
mock stream's `run_scenario()` loop skips `FramePipeline.process()`
entirely — no capture, no derivation, no discard, no transmission occurs
during a pause. This is a genuine privacy control, not just a UI toggle:
`_capture_paused` gates the actual pipeline call in `mock_rb3_stream.py`.

## Confidence gating

Posture-proxy derived scores are only meaningful when a person is actually
present in frame. `derive_features()` sets `confidence = 0.9` when
`presence_detected` is true and `confidence = 0.3` otherwise, and the
backend channel (`Rb3DeviceChannel._to_live_signal_events`) only emits
posture/presence-derived `LiveSignalEvent`s when `confidence_score > 0.0` —
ambient_lux and motion_load (which don't require a person to be
meaningful) are always emitted.

## Relationship to the shared privacy documentation

This document is package-specific. See also:
- [`../../docs/privacy-and-limitations.md`](../../docs/privacy-and-limitations.md) —
  project-wide ML platform privacy/limitations documentation.
- [`../../shared/schemas/rb3_context_frame.schema.json`](../../shared/schemas/rb3_context_frame.schema.json) —
  the canonical non-identifying frame schema this module's `Rb3FeatureEvent`
  is a superset of.
- [`../../PRIVACY.md`](../../PRIVACY.md) — project-wide privacy principles.
