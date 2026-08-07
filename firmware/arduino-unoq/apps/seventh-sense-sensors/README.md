# seventh-sense-sensors

The production Seventh Sense App Lab project: one unified sketch + board-side Python app
initializing all six confirmed Modulino modules, streaming real sensor events to the Windows
backend over Wi-Fi, and accepting local orchestration commands for Pixels and Buzzer.

The importable demo package is saved beside this folder as
`seventh-sense-sensors-demo-ready-over-wifi.zip`. It contains one root
`seventh-sense-sensors` folder with `app.yaml`, `python/`, and `sketch/`.

## Demo-ready Wi-Fi flow, 2026-08-07

The board sends distance, temperature, and humidity directly to the laptop at
`192.168.1.81:8420`. The dashboard exposes them as three separate values on the
Arduino UNO Q card. Starting **Breathe with Nori** calls the backend support
orchestrator; the board polls the outbound command queue and runs a non-blocking
4-second inhale / 6-second exhale light pulse. Completing or cancelling the
reset queues `outputs_clear`, which turns the Pixels and Buzzer off.

For the demo:

1. Start the backend bound to `0.0.0.0:8420` and allow TCP 8420 on the Private
   Windows Firewall profile.
2. Confirm the laptop Wi-Fi address is `192.168.1.81` and the UNO Q is on the
   same network.
3. Import `seventh-sense-sensors-demo-ready-over-wifi.zip` into App Lab and
   press **Run**.
4. Confirm App Lab logs show `B5_FORWARD_BATCH status=200` and
   `COMMAND_POLLED` when a guided reset starts.
5. Open the dashboard at `http://192.168.1.81:4177`, verify the Arduino card
   shows fresh distance, room temperature, and relative humidity, then select
   **Breathe with Nori** and confirm the Pixels pulse.

## Module status

| Module | Status |
| --- | --- |
| Pixels | Demo-ready — discovery, all 8 pixels, six state colors, non-blocking guided-breathing pulse, `outputs.clear` |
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
- The saved package is demo-ready for the current Wi-Fi layout. Moving to a
  different network requires changing the two backend URLs or supplying the
  documented environment overrides.
- The backend must be bound to `0.0.0.0:8420` with a Private-profile Windows
  Firewall rule. This is an explicit local-network demo dependency.
- **CC-035** — the forwarding worker is a daemon thread with no verified App Lab shutdown hook;
  anything queued or in flight is lost on Stop, not gracefully drained.
