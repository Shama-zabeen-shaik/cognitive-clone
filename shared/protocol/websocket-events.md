# WebSocket Events (Skeleton)

Event names/topics expected to flow over the local WebSocket hub hosted by
the Windows control surface. Payload details TBD — this is a topic-naming
skeleton only.

## Sensing topics (device → hub)

- `sensor.watch.feature_frame` — payload conforms to
  [`watch_feature_frame.schema.json`](../schemas/watch_feature_frame.schema.json)
- `sensor.rb3.context_frame` — payload conforms to
  [`rb3_context_frame.schema.json`](../schemas/rb3_context_frame.schema.json)
- `sensor.phone.context_frame` — payload conforms to
  [`phone_context_frame.schema.json`](../schemas/phone_context_frame.schema.json)
- `sensor.arduino.event_frame` — payload conforms to
  [`arduino_event_frame.schema.json`](../schemas/arduino_event_frame.schema.json)

## Control / state topics (hub ↔ device)

- `device.state` — payload conforms to
  [`device_state.schema.json`](../schemas/device_state.schema.json). Also
  used by the Android phone integration (see below) to report
  connect/disconnect.
- `device.command_ack` — `{command_id, status, detail}`. Broadcast when the
  phone acknowledges a dispatched command (Android integration only, so
  far).
- `user.profile.update` — payload conforms to
  [`user_profile.schema.json`](../schemas/user_profile.schema.json)

## Dispatch topics (hub → device)

- `intervention.dispatch` — payload conforms to
  [`intervention.schema.json`](../schemas/intervention.schema.json)

## Android phone — resolved (superseding the "sensor.phone.context_frame"
## entry above and the open items below, for this device only)

The phone does **not** publish `sensor.phone.context_frame` on this
broadcast-only hub. It connects to a separate, bidirectional, per-device
endpoint — `WS /api/v1/devices/phone/ws` — because command dispatch needs a
delivered/acked round trip this hub was never built for (see
`app/api/ws.py`'s own comment: "broadcast-only from the server's
perspective"). Full envelope format, authentication (pairing token →
session token), and framing are specified in
[`docs/protocol/android-device-protocol.md`](../../docs/protocol/android-device-protocol.md)
and [`schemas/android/`](../../schemas/android/). Normalized phone events
still end up flowing through the same fusion/scoring pipeline as every
other device, and phone connect/command-ack state is still mirrored onto
*this* hub's `device.state` / `device.command_ack` topics above, so the
dashboard frontend doesn't need a second WebSocket connection to observe
phone status.

## Open items (watch / RB3 / Arduino — unaffected by the above)

- TBD — exact envelope format (topic + payload vs. flat message).
- TBD — authentication/framing for the local WebSocket connection.
- TBD — verify against device SDK once each companion app is implemented.
