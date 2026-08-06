# Watch Integration Contract

## Architecture

```
WRD6100 Watch (or mock stream)
    ↕ WatchTransport (mock / mobile_relay / direct_backend / stub)
    ↕ WS /api/v1/devices/watch/ws
Snapdragon X Elite backend (WatchDeviceChannel)
    ↕ LiveStateService.ingest_events()
    ↕ WS /api/v1/live (hub broadcast)
React dashboard (WatchDevice page)
```

The watch is a contributor to the central state estimate, not the sole
decision maker. No diagnosis, no medical claims.

## Transport Selection

| Mode | When to use | Status |
|------|-------------|--------|
| `mock` | Demo, CI, development | ✅ Fully operational |
| `mobile_relay` | Phone as gateway (preferred real-device path) | ⚠️ Simulated (no verified watch-to-phone tooling) |
| `direct_backend` | Watch with direct network access | ⚠️ Implemented, unverified on real hardware |
| `stub` | Real hardware not configured | ✅ Honest stub, fails clearly |

## Registration

Frame: `watch_register` (type field)

```json
{
  "type": "watch_register",
  "schemaVersion": "1.0",
  "deviceId": "watch-wrd6100-demo",
  "deviceName": "WRD6100 Mock",
  "transportMode": "mock",
  "pairingToken": "watch-mock-trusted",
  "capabilities": [...]
}
```

Response: `watch_registration_ack`

```json
{
  "type": "watch_registration_ack",
  "accepted": true,
  "sessionId": "<uuid>",
  "sessionToken": "<token>",
  "serverTime": "<iso8601>"
}
```

## Feature Events

Frame: `watch_feature` (type field)

All values are derived features — never raw physiological data.

Key fields:
- `eventId` — unique UUID, used for deduplication
- `sequenceNumber` — monotonically increasing per session
- `sampleTimestamp` — watch-side sample time (not arrival time)
- `relayTimestamp` — phone relay receipt time (mobile_relay only)
- `transportMode` — mock / mobile_relay / direct_backend
- `activityLevel` — 0.0–1.0 unitless
- `hrTrend` — rising / falling / stable / unavailable
- `hrRelativeToBaseline` — bpm deviation from personal median (null if immature)
- `hrSignalQuality` — 0.0–1.0
- `baselineMaturity` — 0.0–1.0 (features relative to baseline only when ≥ 0.3)
- `confidenceScore` — 0.0–1.0

## Heartbeat

Frame: `watch_heartbeat`

Sent every ~30 ticks. Carries `queueSize` and `batteryLevel`.

## Reliability

- **Deduplication**: by `eventId` (not sequence number alone)
- **Sequence gaps**: accepted for offline replay, logged as diagnostic
- **Offline queue**: bounded at 2000 events, oldest-first eviction
- **Reconnect**: exponential backoff with full jitter
- **Batch drain**: on reconnect, all queued events replayed in order

## Command Flow

Backend → watch:

```json
{
  "type": "watch_command",
  "commandId": "<uuid>",
  "targetDeviceId": "watch-wrd6100-demo",
  "interventionType": "GUIDED_BREATHING",
  "issuedAt": "<iso8601>",
  "expiresAt": "<iso8601>",
  "durationSeconds": 120,
  "intensity": 0.5,
  "breathingPattern": {
    "inhaleSeconds": 4.0,
    "holdSeconds": 0.0,
    "exhaleSeconds": 6.0,
    "restSeconds": 1.0,
    "cycles": 4,
    "allowBreathHold": false
  },
  "allowSnooze": true,
  "allowCancel": true,
  "sourceMode": "simulated"
}
```

Watch → backend (status transitions):

```json
{
  "type": "watch_command_ack",
  "commandId": "<uuid>",
  "deviceId": "watch-wrd6100-demo",
  "sessionId": "<uuid>",
  "sessionToken": "<token>",
  "status": "ACCEPTED | STARTED | COMPLETED | CANCELLED | FAILED | TIMED_OUT | SNOOZED",
  "detail": "<optional string>",
  "userFeedback": "helpful | not_helpful | false_alarm | null"
}
```

## Dashboard Events (hub broadcast)

Topic: `device.state` — watch connect/disconnect
Topic: `device.command_ack` — command status transitions
Topic: `dashboard.state` — fused cognitive state (includes watch signals)

## Versioning

`schemaVersion: "1.0"` — bump together with protocol changes.
Frames with unknown schema versions are rejected with a clear reason.

## Failure Behavior

- Invalid pairing token → `registration_ack.accepted = false`
- Unauthorized event → `status: "rejected"`
- Duplicate event → `status: "duplicate"` (idempotent)
- Stale command (expired) → `status: "TIMED_OUT"`
- Malformed frame → WebSocket closed with code 4400
- Watch absent → scoring pipeline continues with lower confidence
