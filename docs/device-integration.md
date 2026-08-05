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

- **Role:** User check-ins, notification-pressure simulation, intervention
  display.
- **Integration path:** Prefer a web companion (browser-based) over a native
  APK unless a native capability proves necessary.
- **Transport:** TBD — likely WebSocket to the laptop hub over local network.
- **Status:** TBD — verify against device SDK / browser capability set.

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
- **Integration path:** Not a serial protocol — see correction below. MCU↔board
  Python uses Arduino's RouterBridge (`Bridge.notify()`/`Bridge.provide_safe()`);
  board↔Windows uses direct-LAN HTTP into the existing backend's
  `POST /api/v1/signals/batch`. See
  [`firmware/arduino-unoq/apps/seventh-sense-sensors/README.md`](../firmware/arduino-unoq/apps/seventh-sense-sensors/README.md)
  and [`integration/b5-bridge/README.md`](../integration/b5-bridge/README.md).
- **Transport:** RouterBridge (internal, MCU↔QRB2210 Linux) + direct Wi-Fi LAN,
  board→Windows HTTP. USB serial (COM5) was investigated early on and is
  confirmed **not** the transport in use — see
  [`shared/protocol/serial-commands.md`](../shared/protocol/serial-commands.md).
  `adb reverse` was also investigated and abandoned (payload never transferred
  through the tunnel) — direct LAN replaced it.
- **Status:** Board→Windows event ingestion **complete and verified** (all six
  sensor signal types land in the real backend). Windows→board command
  dispatch (Pixels/Buzzer) and canonical feature-name/unit alignment are
  **not yet integrated** — do not describe the Arduino integration as
  complete. See `feedback/issue-log.md`, CC-029 through CC-035.

## See also

- [`device-fallback-plan.md`](device-fallback-plan.md) — mock data path per
  device if it isn't available at demo time.
