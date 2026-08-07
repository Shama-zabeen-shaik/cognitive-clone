# seventh-sense-sensors

The production Seventh Sense App Lab project: one unified sketch + board-side Python app
initializing all six confirmed Modulino modules, streaming real sensor events to the Windows
backend, and accepting local orchestration commands for Pixels and Buzzer.

**Not yet exported/vendored as a `.zip`**, unlike `stage2-notify-test`/`stage3-roundtrip-test`
above it in this directory. Those were frozen the moment they passed, because each was a narrow,
complete proof of one mechanism. This app is still active development — Knob reliability and
Windows→board control are both open — so freezing it now would misrepresent it as done. It will be
exported, vendored, committed, and recovery-tested the same way once it reaches a stable point.

## Status, 2026-08-05

Board-to-Windows event ingestion is **complete and verified**. Canonical
feature-name/unit alignment is implemented and tested in the backend. The
Windows-to-board command server and dispatcher are implemented in source, but
the command server has **not yet been deployed and verified on the attached
physical board**. Do not describe bidirectional Arduino control as verified
until `GET :8765/health` and a real Pixels command pass.

## Module status

| Module | Status |
| --- | --- |
| Pixels | Verified — discovery, all 8 pixels, low/moderate explicit brightness, six state colors, `outputs.clear` |
| Buttons | Verified — debounced, edge-triggered, `button.helpful`/`button.not_helpful`, confirmed non-blocking |
| Knob | **Proven functional but intermittent across runs** — see `feedback/issue-log.md` CC-031. Root cause not confirmed; code reviewed clean on two separate occasions |
| Distance | Verified — median-of-3 filtered, 80 mm deadband (justified from observed bench noise, not guessed), 10 s heartbeat |
| Thermo | Verified — temperature and humidity, independently deadbanded |
| Buzzer | Verified — one-shot, confirmed non-blocking from library source (the module's own hardware times playback, not the sketch) |

## Architecture

```
Modulino Sensors (Buttons, Knob, Distance, Thermo)
        |  I2C / Qwiic
STM32U585 sketch — event shaping (debounce, coalesce, rate-limit, deadband)
        |  Arduino_RouterBridge: Bridge.notify() / Bridge.provide_safe(), packed single-argument
        |  RPC, signed (int32_t) integer parameters throughout
Board-side Python (App Lab App)
        |  bounded queue -> daemon worker thread -> batched HTTP POST, retry/backoff
Windows backend (apps/windows-control-surface/backend)
        POST /api/v1/signals/batch  ->  LiveSignalEvent  ->  existing ingestion pipeline

Pixels / Buzzer  <---  Bridge.provide_safe()  <---  board command queue  <---  Windows orchestration
```

Full attempt-by-attempt history, including the two abandoned transport hypotheses that preceded
direct LAN, is in `feedback/issue-log.md` (CC-027 through CC-035) and
`handoff/arduino-unoq-bringup-prompt.md` (Stage 3 and Stage 4/B5-A result sections).

## RouterBridge event/command contract

| Direction | Topic | Payload | Product event/command |
| --- | --- | --- | --- |
| MCU → Python | `module_inventory` | 6-bit bitmask | internal diagnostic only |
| MCU → Python | `button_event` | `button_id` (0/1) | `button.helpful` / `button.not_helpful` |
| MCU → Python | `knob_event` | intensity, clamped 0–100 | `knob.intensity` |
| MCU → Python | `distance_event` | millimetres, filtered | `distance.mm` |
| MCU → Python | `thermo_temp_event` | centidegrees C | `thermo.celsius` |
| MCU → Python | `thermo_humidity_event` | centipercent RH | `thermo.humidity` |
| Python → MCU | `start_stream` | dummy `int32_t` | readiness handshake, gates all input emission |
| Python → MCU | `pixels_state` | state code 0–5 | `pixels.state` (CALM/LOAD_RISING/OVERLOAD/FOCUS/BREATHING/OFF) |
| Python → MCU | `buzzer_once` | dummy `int32_t` | `buzzer.once` |
| Python → MCU | `outputs_clear` | dummy `int32_t` | `outputs.clear` |

Board-facing names remain in the raw event audit trail. The backend mirrors
them into canonical model inputs: distance millimetres to screen-distance
centimetres, knob 0–100 to self-report 0–10, plus room temperature and
humidity. Slow environmental values have a bounded five-minute hold with
explicit age metadata. The sketch emits a 15-second Thermo heartbeat so an
unchanged room does not look disconnected after the updated sketch is
deployed.

The board app accepts `SEVENTH_SENSE_SIGNALS_URL`,
`SEVENTH_SENSE_DEVICE_ID`, `SEVENTH_SENSE_COMMAND_HOST`,
`SEVENTH_SENSE_COMMAND_PORT`, and `SEVENTH_SENSE_COMMAND_TOKEN` environment
overrides. When a command token is configured, Windows must provide the same
value as `SEVENTH_SENSE_ARDUINO_COMMAND_TOKEN`; otherwise the endpoint reports
`development_open` in `/health` and must not be treated as production-secure.

## Known limitations (see `feedback/issue-log.md` for full detail)

- **CC-031** — Knob intermittent across runs, root cause unconfirmed.
- **CC-032** — resolved in source and automated tests; physical updated-sketch
  verification remains.
- **CC-033** — implemented in source; physical App Lab deployment/verification
  remains.
- **CC-034** — current transport is not production-safe: requires the backend bound to
  `0.0.0.0:8420` (not the loopback-only default), a manually-added Windows Firewall rule, and a
  hardcoded LAN IP tied to one machine's current address.
- **CC-035** — the forwarding worker is a daemon thread with no verified App Lab shutdown hook;
  anything queued or in flight is lost on Stop, not gracefully drained.
