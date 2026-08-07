# Local device event protocol

The Snapdragon X Elite laptop is the local hub. Device adapters use their
versioned wire protocols for delivery, acknowledgement, sequencing, and
reconnects. The laptop maps those frames into the shared semantic
[`SensorEvent`](../schemas/sensor_event.schema.json) vocabulary and then into
scalar `LiveSignalEvent` rows for windowing and model input.

This distinction is intentional:

- **Wire frame**: transport reliability and device-specific fields.
- **SensorEvent**: one semantic event for the multi-device product story.
- **LiveSignalEvent**: one normalized numeric value for storage and fusion.

Every surface must preserve `source_mode` as `live`, `recorded`, or `simulated`.
A connected heartbeat does not make a sensor contribution live; a contribution
is live only while accepted feature events are fresh.

## Local endpoints

| Producer / consumer | Local endpoint | Transport |
| --- | --- | --- |
| Watch | `WS /api/v1/devices/watch/ws` | Bidirectional WebSocket |
| RB3 Gen 2 | `WS /api/v1/devices/rb3/ws` | Bidirectional WebSocket |
| Phone | `WS /api/v1/devices/phone/ws` | Bidirectional WebSocket |
| Arduino sensor app | `POST /api/v1/signals/batch` | HTTP on the local LAN |
| Arduino outputs | `GET /health`, `POST /command` on board port `8765` | HTTP on the local LAN |
| Dashboard | `WS /api/v1/live` | Server-to-dashboard WebSocket |

Pairing/session authentication and exact device wire frames are documented in
the watch, RB3, and Android integration contracts. The Arduino output listener
must not be advertised as live until its `/health` check and a physical output
command both pass.

## Canonical event types

| `event_type` | Source | Meaning | Current wire mapping |
| --- | --- | --- | --- |
| `watch_feature_frame` | watch | Derived movement, activity, heart-rate trend, or wrist-temperature trend | `watch_feature` / `watch_feature_batch` |
| `rb3_context_frame` | rb3 | Derived posture, presence, motion, and brightness context; never raw pixels | `rb3_feature` / `rb3_feature_batch` |
| `arduino_workspace_frame` | arduino | Proximity estimate, room temperature, humidity, or control state | `POST /signals/batch` with Arduino `LiveSignalEvent` rows |
| `arduino_feedback_frame` | arduino | Helpful/not-helpful button or knob preference | `POST /signals/batch` with feedback signal types |
| `phone_buddy_prompt_state` | phone | Optional prompt lifecycle | phone `event` or command acknowledgement |
| `phone_breathing_state` | phone | User-accepted breathing lifecycle | phone `event` or command acknowledgement |
| `intervention_command` | laptop | Optional local support command | phone `command`, `watch_command`, or Arduino `/command` |
| `cognitive_state_update` | laptop | Fused, probabilistic product state | dashboard topic `dashboard.state` |

Canonical envelope example:

```json
{
  "schema_version": "1.0",
  "timestamp": "2026-08-06T22:41:16.611897Z",
  "source": "phone",
  "event_type": "phone_buddy_prompt_state",
  "payload": { "state": "accepted" },
  "source_mode": "live",
  "device_id": "phone-device-id",
  "event_id": "event-id",
  "correlation_id": "intervention-id"
}
```

## Dashboard topics

The broadcast hub wraps messages as `{ "topic": "...", "payload": {...} }`.
Current topics are:

- `dashboard.state`: fused `cognitive_state_update` projection.
- `signals.model-inputs`: current local model inputs and source mode.
- `device.state`: connection and last-seen state.
- `device.command_ack`: device acknowledgement for a local command.
- `intervention.dispatch`: support recommendation dispatched by the laptop.
- `training.run_update`: local model-training status.

The live timeline contract is
[`live_timeline_event.schema.json`](../schemas/live_timeline_event.schema.json).
Timeline items must be produced from accepted frames or acknowledged commands,
not inferred from a socket being open. Unsupported steps stay absent rather
than being filled with simulated-looking live entries.

## Privacy and language invariants

- Raw RB3 camera frames are processed and discarded on the device; they do not
  enter these events.
- Events describe observations and estimates, not diagnoses or emotions.
- Wrist skin temperature is not core body temperature.
- Arduino distance is an **uncalibrated proximity estimate** until a physical
  calibration procedure has passed.
- The phone does not read work-notification content.
