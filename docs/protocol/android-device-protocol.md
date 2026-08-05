# Android Device Protocol (schemaVersion 1.0)

How the Android phone module talks to the Cognitive Clone laptop backend
(`apps/windows-control-surface/backend`). This formalizes and supersedes the
"TBD" phone entries in
[`shared/protocol/websocket-events.md`](../../shared/protocol/websocket-events.md)
and [`device-integration.md`](../device-integration.md) §2 — see those files
for how the phone fits alongside the watch/RB3/Arduino integrations.

## Transport

- **Endpoint:** `ws://<laptop-host>:8420/api/v1/devices/phone/ws` — a
  bidirectional channel on the *existing* FastAPI backend (port 8420), not a
  separate server. Implemented in
  `apps/windows-control-surface/backend/app/api/devices.py` /
  `app/services/device_channel.py`.
- **USB/ADB mode (default):** `adb reverse tcp:8420 tcp:8420`, phone connects
  to `ws://127.0.0.1:8420/api/v1/devices/phone/ws`.
- **Wi-Fi mode:** phone connects to `ws://<laptop-lan-ip>:8420/...` — same
  endpoint, configured laptop IP instead of `127.0.0.1`.
- Only one phone is supported at a time in this hackathon-scope
  implementation (`PhoneDeviceChannel` is a single-connection manager); a
  second registration attempt while one is connected simply replaces it.

## Authentication

1. Server exposes a pairing token via `GET /api/v1/devices/pairing-token`
   (development-environment only — 403 otherwise). Either
   `SEVENTH_SENSE_DEVICE_PAIRING_TOKEN` (`.env`) or, if unset, a random token
   generated once per server process and logged at startup.
2. The phone's first frame after the WS opens must be a `register` frame
   (see [`schemas/android/registration.schema.json`](../../schemas/android/registration.schema.json))
   including that `pairingToken`.
3. Server responds with a `registration_ack`: `{accepted: true, sessionId,
   sessionToken, serverTime}` or `{accepted: false, reason}`
   (`invalid_pairing_token` is the only current reason).
4. Every subsequent frame from the phone (`event`, `event_batch`,
   `heartbeat`) must carry the issued `sessionId` + `sessionToken`; frames
   that don't match are silently rejected (`event_ack.status = "rejected"`,
   reason `not_registered_or_bad_session`).

## Frame types (phone → server)

| `type`         | Schema                                                                                       | Server response |
|----------------|-----------------------------------------------------------------------------------------------|------------------|
| `register`     | [`registration.schema.json`](../../schemas/android/registration.schema.json)                  | `registration_ack` |
| `event`        | [`event-envelope.schema.json`](../../schemas/android/event-envelope.schema.json)              | `event_ack` |
| `event_batch`  | array of the above, replayed after reconnection (Module 11 offline sync)                      | one `event_ack` per event, in order |
| `heartbeat`    | `{deviceId, sessionId, sessionToken, timestamp, queueSize}`                                    | none |
| `command_ack`  | [`command-ack.schema.json`](../../schemas/android/command-ack.schema.json)                    | none (broadcast to dashboard as `device.command_ack`) |

## Frame types (server → phone)

| `type`     | Schema | Trigger |
|------------|--------|---------|
| `command`  | [`command-envelope.schema.json`](../../schemas/android/command-envelope.schema.json) | `POST /api/v1/devices/phone/commands` (dashboard dev controls / future automated triggers) |

## Event normalization

Each `event` envelope's `payload` is mapped onto the existing
`LiveSignalEvent` contract (`app/schemas/events.py`) and pushed through the
*same* `LiveStateService.ingest_events()` pipeline the simulator already
drives (see `docs/ml-workflow.md`, "a real device integration is a drop-in
replacement for the simulator's event source"):

```json
// Android sends:
{
  "type": "event", "schemaVersion": "1.0", "eventId": "…", "sequenceNumber": 42,
  "eventType": "context.notification_load", "timestamp": "2026-08-04T09:00:00Z",
  "deviceId": "…", "sessionId": "…", "sessionToken": "…", "source": "android_phone",
  "payload": { "signal_type": "notification_load_score", "value": 0.42, "quality": 1.0 }
}
```
```python
# Server normalizes to (app/services/device_channel.py:_to_live_signal_event):
LiveSignalEvent(
    event_id="…", device_id="…", device_type=DeviceType.phone,
    timestamp=..., signal_type="notification_load_score", value=0.42,
    quality=1.0, source_mode=SourceMode.live,
    metadata={"event_type": "context.notification_load", "event_id": "…", "sequence_number": 42},
)
```

Any `payload` keys beyond `signal_type`/`value`/`unit`/`quality` are
preserved verbatim in `LiveSignalEvent.metadata`.

## Reliability

- **Dedup:** last 500 `eventId`s per phone session are tracked in memory;
  a repeated `eventId` returns `event_ack.status = "duplicate"` and is never
  re-ingested (verified in
  `apps/windows-control-surface/backend/tests/test_device_channel.py`).
- **Ordering:** `sequenceNumber` is tracked per phone; a non-increasing
  sequence number is accepted (needed for offline-queue replay after
  reconnection) but logged, never rejected outright — dedup by `eventId` is
  the actual correctness guarantee, sequence number is for diagnostics/gap
  detection.
- **Command delivery:** `POST /api/v1/devices/phone/commands` returns `409`
  immediately if no phone is connected — commands are never silently
  dropped or queued server-side; the *phone* is responsible for its own
  offline event queue (Module 11), not the laptop for outbound commands.
- **Ack status:** `GET /api/v1/devices/phone/commands/{command_id}` reports
  `pending` until a `command_ack` frame arrives, then the phone-reported
  status (`ACCEPTED`/`STARTED`/`COMPLETED`/`CANCELLED`/`FAILED`/`TIMED_OUT`).

## Dashboard observability

Phone connection/command events are also broadcast on the existing
`WS /api/v1/live` hub (`shared/protocol/websocket-events.md`) so the
frontend can render live status without polling:

- `device.state` — `{device_id, device_type: "phone", connected, connection_mode?, session_id?}`
- `device.command_ack` — `{command_id, status, detail}`

## Versioning

`schemaVersion: "1.0"` on every frame. Breaking changes bump this value and
a new `schemas/android/*.schema.json` revision is added alongside (not
overwriting) the previous one.
