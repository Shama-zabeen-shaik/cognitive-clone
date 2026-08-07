# Seventh Sense live demo storyline

## Product promise

Seventh Sense is a private cognitive companion. It combines derived,
privacy-safe observations from nearby devices, reasons on the Snapdragon X
Elite laptop, and offers optional support. It does not diagnose a person,
infer emotions, read work-notification content, or monitor employees.

The Watch is the opening signal **when a body or activity pattern changes**;
it is not always the trigger. A phone, workspace, or posture observation may
start context gathering in other sessions. The laptop waits for corroborating
context before recommending support.

## Device communication story

| Device | Product role | Sends to laptop | Receives from laptop |
| --- | --- | --- | --- |
| Galaxy Watch 7 / watch adapter | Body and activity context | Movement/activity, heart-rate trend, wrist skin-temperature trend, sampling and transport state | Optional breathing/haptic command and cancel |
| RB3 Gen 2 | Private posture and room context | Presence, posture proxy, motion load, uncalibrated brightness index | Pause, resume, recalibrate; raw camera retained never |
| Arduino UNO Q | Workspace sensing and physical ambience | Uncalibrated proximity estimate, room temperature, humidity, buttons, knob | Pixel breathing state and optional meeting-safe output commands |
| Galaxy phone | Consent and guidance | Digital context, prompt/breathing lifecycle, helpful/not-helpful feedback | Optional buddy prompt and guided breathing command |
| Snapdragon X Elite laptop | Local fusion and orchestration | Fused state, confidence, modality coverage, recommendation and timeline | Local commands to companions; cloud calls remain zero |

All real-device traffic stays on the local Wi-Fi network. Device-specific wire
frames are normalized into the shared event vocabulary in
[`../shared/protocol/websocket-events.md`](../shared/protocol/websocket-events.md).

## Exact demo sequence

1. Start on the dashboard in `LIVE` local mode. Point out `Cloud calls 0`,
   processing boundary `On-device and local network`, and `raw camera frames
   retained: never`.
2. Show the companion cards. Only call a companion live when a recent accepted
   feature event exists; a heartbeat-only connection is not a contribution.
3. Produce a natural body/activity change on the Watch. The expected timeline
   item is `watch_shift_detected` and the laptop moves from `normal` to
   `shift_noticed`.
4. Say: **“A shift was noticed. Seventh Sense is gathering context before
   speaking.”** The state becomes `gathering_context`.
5. RB3 contributes a posture/presence/motion frame and Arduino contributes a
   proximity/temperature/humidity frame. The timeline records
   `rb3_context_received` and `arduino_workspace_received` only after those
   frames are accepted.
6. The laptop emits `laptop_context_fusion_complete`. Explain the confidence
   and fresh-modality count; do not present the score as a fact about the user.
7. When fresh evidence supports it, the phone receives an optional buddy
   prompt. The state moves through `support_recommended` and
   `waiting_acceptance`; no breathing starts without acceptance.
8. Accept on the phone. The phone reports `phone_breathing_started`. The Watch
   may add haptics and Arduino may add a low-brightness breathing pulse. Each
   timeline step appears only after its command acknowledgement.
9. Stop or finish from a participating surface. Record helpful/not-helpful
   feedback with `user_feedback_received`.
10. When follow-up observations return toward the personal baseline, show
    `recovery_logged` and `recovery_complete`. Say **“The recent pattern moved
    closer to its personal reference.”**

If a body/activity change is not available, begin with another genuinely live
modality and explicitly describe the Watch step as unavailable. Never replace a
missing live step with simulated data under a `LIVE` badge.

## What the dashboard should show

- Source badge: `LIVE`, `SIMULATED DATA`, or `RECORDED`.
- Current state: normal, shift noticed, gathering context, support recommended,
  waiting acceptance, guided breathing active, ambient-only active, or recovery
  complete.
- Fresh companion count and modality coverage. Stale and heartbeat-only devices
  do not contribute to either.
- Device cards with connection state, last feature time, and event freshness.
- A live timeline using the names in
  [`../shared/schemas/live_timeline_event.schema.json`](../shared/schemas/live_timeline_event.schema.json).
- Local inference latency and measured WebSocket command/ack latency per device.
- `Cloud calls 0`, processing boundary `On-device and local network`, and
  `Raw camera retained: never`.
- Arduino distance as **Proximity estimate · uncalibrated** until calibration is
  physically verified.

## Live versus fallback for the current bench

Physical status is determined at demo time, not by this document. During the
2026-08-06 communication validation:

- **Phone:** live Wi-Fi sensing and command acknowledgement passed.
- **Arduino inputs:** live distance, temperature, and humidity ingestion passed.
  Laptop-to-board output control did not pass because port 8765 was not live.
- **RB3 control:** WebSocket heartbeat and pause/resume acknowledgement passed.
  RB3 context contribution did not pass because no feature frame was produced.
- **Watch:** the installed Galaxy Watch 7 app had previously streamed verified
  live heart rate and wrist temperature and completed a breathing command, but
  the stream was stale during this validation because the Wi-Fi/ADB connection
  dropped.

Use the real device for every passing row and a clearly labeled per-device
fallback for each failing row. Fallback data must remain `simulated`; public
research data is `recorded` and must not be described as a live user.

## Demo language

Say:

- “A shift was noticed.”
- “A body/activity pattern changed.”
- “Cognitive load may be rising.”
- “Gathering context before speaking.”
- “Quiet support is available if it would help.”
- “These are private observations, not diagnoses.”
- “The camera becomes derived posture context on RB3; raw frames are discarded.”

Do not say:

- “Stress/anxiety/emotion was detected.”
- “The user is overwhelmed or distressed.”
- “The camera sees that the user looks stressed.”
- “Body temperature” for a wrist skin-temperature reading.
- “Screen distance” as a calibrated measurement before calibration passes.
- “Every device is live” when one is stale, heartbeat-only, or simulated.

## Meeting-safe behavior

The phone prompt is optional, Watch haptics are gentle, Arduino pixels use a
low-brightness pulse, and the buzzer stays disabled. If the user declines or
the phone is unavailable, the system may use `ambient_only_active` only when
the user’s saved preference allows it; otherwise it continues observing.
