# RB3 Vision Context Integration Contract

## Architecture

```
RB3 Gen 2 Vision Kit (or mock stream)
    ↕ Rb3Transport (mock / direct_backend / stub)
    ↕ WS /api/v1/devices/rb3/ws
Snapdragon X Elite backend (Rb3DeviceChannel)
    ↕ LiveStateService.ingest_events()
    ↕ WS /api/v1/live (hub broadcast)
React dashboard (RB3 Vision Kit page)
```

The RB3 device is a contributor to the central state estimate, not the sole
decision maker. No diagnosis, no medical claims, no face recognition, no
raw video, no biometric identification. See `docs/privacy-model.md`.

## Transport Selection

| Mode | When to use | Status |
|------|-------------|--------|
| `mock` | Demo, CI, development | ✅ Fully operational |
| `direct_backend` | RB3 device with direct network access | ⚠️ Implemented, unverified on real hardware |
| `stub` | Real hardware not configured | ✅ Honest stub, fails clearly |

## Registration

Frame: `rb3_register` (type field)

```json
{
  "type": "rb3_register",
  "schemaVersion": "1.0",
  "deviceId": "rb3-vision-demo",
  "deviceName": "RB3 Gen 2 Vision Kit Mock",
  "transportMode": "mock",
  "pairingToken": "rb3-mock-trusted",
  "capabilities": [...]
}
```

Response: `rb3_registration_ack`

```json
{
  "type": "rb3_registration_ack",
  "accepted": true,
  "sessionId": "<uuid>",
  "sessionToken": "<token>",
  "serverTime": "<iso8601>"
}
```

## Feature Events

Frame: `rb3_feature` (type field)

All values are derived, non-identifying features — never raw frames.

Key fields:
- `eventId` — unique UUID, used for deduplication
- `sequenceNumber` — monotonically increasing per session
- `sampleTimestamp` — device-side sample time (not arrival time)
- `transportMode` — mock / direct_backend
- `ambientLux` — estimated ambient lighting level
- `motionLoad` — 0.0–1.0 unitless environmental motion/activity load
- `presenceDetected` — generic (non-identifying) presence boolean
- `personPresentRatio` — windowed presence ratio, 0.0–1.0
- `slouchScoreMean` / `headForwardScoreMean` — coarse posture-proxy scores
- `restlessnessScore` — derived movement/fidgeting score
- `awayFromDeskRatio` — windowed complement of presence ratio
- `baselineMaturity` — 0.0–1.0 (features relative to baseline only when sufficient)
- `confidenceScore` — 0.0–1.0 (gated by presence for posture-related scores)
- `frameCaptured` / `frameDiscarded` — attestation booleans from the
  capture→derive→discard pipeline; never a frame reference
- `capturePaused` — true while the user has paused capture

## Heartbeat

Frame: `rb3_heartbeat`

Sent every ~30 ticks. Carries `queueSize` and `capturePaused`.

## Reliability

- **Deduplication**: by `eventId` (not sequence number alone)
- **Sequence gaps**: accepted for offline replay, logged as diagnostic
- **Offline queue**: bounded at 2000 events, oldest-first eviction
- **Reconnect**: exponential backoff with full jitter
- **Batch drain**: on reconnect, all queued events replayed in order

## Command Flow (software-only control, no invented hardware actuator)

Backend → RB3:

```json
{
  "type": "rb3_command",
  "commandId": "<uuid>",
  "targetDeviceId": "rb3-vision-demo",
  "controlType": "PAUSE_CAPTURE | RESUME_CAPTURE | RECALIBRATE_BASELINE | CANCEL",
  "issuedAt": "<iso8601>",
  "expiresAt": "<iso8601>",
  "reasonCode": "dashboard_manual",
  "sourceMode": "simulated"
}
```

RB3 → backend (status transitions):

```json
{
  "type": "rb3_command_ack",
  "commandId": "<uuid>",
  "deviceId": "rb3-vision-demo",
  "sessionId": "<uuid>",
  "sessionToken": "<token>",
  "status": "ACCEPTED | STARTED | COMPLETED | CANCELLED | FAILED | TIMED_OUT",
  "detail": "<optional string>"
}
```

## Dashboard Events (hub broadcast)

Topic: `device.state` — RB3 connect/disconnect
Topic: `device.command_ack` — command status transitions
Topic: `dashboard.state` — fused cognitive state (includes RB3 signals)

## Versioning

`schemaVersion: "1.0"` — bump together with protocol changes.
Frames with unknown schema versions are rejected with a clear reason.

## Failure Behavior

- Invalid pairing token → `registration_ack.accepted = false`
- Unauthorized event → `status: "rejected"`
- Duplicate event → `status: "duplicate"` (idempotent)
- Stale command (expired) → `status: "TIMED_OUT"`
- Malformed frame → WebSocket closed with code 4400
- RB3 absent → scoring pipeline continues with lower confidence
