# Device Integration

Phase 1 skeleton — one section per device. Protocol/transport details marked
TBD where not yet confirmed against the actual device SDK.

## 1. Snapdragon X Elite laptop (Windows control surface)

- **Role:** Local fusion/scoring, orchestration, performance metrics,
  privacy dashboard.
- **Integration path:** Native Windows app (packaged as `.EXE`). Hosts the
  local WebSocket hub described in
  [`shared/protocol/websocket-events.md`](../shared/protocol/websocket-events.md).
- **Transport:** Acts as the hub other devices connect to (WebSocket for
  phone/watch/RB3, serial for Arduino UNO Q).
- **Status:** TBD — verify against device SDK for NPU inference bindings
  (see [`edge-first-architecture.md`](edge-first-architecture.md)).

## 2. Samsung Galaxy S25 Ultra (phone companion)

- **Role:** Personal behavior and context module — activity/mobility,
  screen/interaction rhythm, app-usage and notification-load summaries,
  device context, optional semantic location; presents check-ins and
  interventions (nudges, breathing, focus/recovery mode).
- **Integration path:** **Native Android app** (Kotlin/Jetpack Compose,
  `android/`) — supersedes the earlier "prefer a web companion" note above.
  The behavioral signals this device is responsible for
  (`UsageStatsManager`, `NotificationListenerService`,
  Activity Recognition Transition API, foreground-service sensing) are not
  reachable from a browser sandbox, so a native APK is required, not just
  preferred. See
  [`docs/android-module-architecture.md`](android-module-architecture.md).
- **Transport:** WebSocket to the laptop's *existing* backend, not a
  separate hub — `ws://<host>:8420/api/v1/devices/phone/ws` (USB/ADB reverse
  by default, Wi-Fi as an alternate mode). Full frame-level contract in
  [`docs/protocol/android-device-protocol.md`](protocol/android-device-protocol.md).
- **Status:** In progress on `feature/cognitive-clone-phone` — protocol
  layer and backend integration implemented and tested; see
  [`docs/android-real-device-validation.md`](android-real-device-validation.md)
  for what's verified so far vs. deferred until a physical phone is
  connected.

## 3. WRD6100 SKU1 DVT1.1 watch

- **Role:** Body/activity context — activity level, stillness duration,
  motion variability, HR trend (if accessible), skin temperature trend (if
  accessible). No diagnosis, no medical claims.
- **Integration path:** TBD — verify against device SDK for the available
  data channels and pairing/companion-app requirements.
- **Transport:** TBD.
- **Status:** Not started. See
  [`apps/watch-ingestion/README.md`](../apps/watch-ingestion/README.md).

## 4. RB3 Gen 2 Vision Kit

- **Role:** Environmental context — lighting level, motion/environment load,
  non-identifying privacy-safe features only. No face recognition. No raw
  video storage by default.
- **Integration path:** TBD — verify against device SDK for the camera/vision
  pipeline API.
- **Transport:** TBD.
- **Status:** Not started. See
  [`apps/rb3-vision-context/README.md`](../apps/rb3-vision-context/README.md).

## 5. Arduino UNO Q

- **Role:** Physical intervention layer — pixels, buttons, knob, distance,
  thermo, buzzer.
- **Integration path:** Serial command protocol from the Windows control
  surface. See
  [`shared/protocol/serial-commands.md`](../shared/protocol/serial-commands.md).
- **Transport:** USB serial (TBD baud rate / framing — verify against device
  SDK once firmware is written).
- **Status:** Not started. See
  [`firmware/arduino-unoq/README.md`](../firmware/arduino-unoq/README.md).

## See also

- [`device-fallback-plan.md`](device-fallback-plan.md) — mock data path per
  device if it isn't available at demo time.
