# seventh-sense-sensors

The production Seventh Sense App Lab project: one unified sketch + board-side Python app
initializing all six confirmed Modulino modules, streaming real sensor events to the Windows
backend, and applying calm physical feedback commands through Pixels and Buzzer.

**Not yet exported/vendored as a `.zip`**, unlike `stage2-notify-test`/`stage3-roundtrip-test`
above it in this directory. Those were frozen the moment they passed, because each was a narrow,
complete proof of one mechanism. This app is still active development — Knob reliability and
Windows→board control are both open — so freezing it now would misrepresent it as done. It will be
exported, vendored, committed, and recovery-tested the same way once it reaches a stable point.

## Status, 2026-08-05

Board→Windows event ingestion and Windows→board command dispatch are **complete and verified**.
Native Arduino readings are normalized into the canonical model feature schema by the Windows
backend. Firmware 0.3 adds the third button, explicit personal-distance calibration, non-blocking
Pixels motion, and opt-in chime patterns. A physical-board validation of those 0.3 behaviors remains
before this version is frozen as a recovery-tested App Lab export.

## Module status

| Module | Status |
| --- | --- |
| Pixels | Implemented — calm warm standby, amber load breathing, teal focus and 4 s/6 s guided breathing; physical 0.3 validation pending |
| Buttons | Implemented — all three debounced and edge-triggered; helpful, not-helpful and distance-calibration events; physical third-button validation pending |
| Knob | **Proven functional but intermittent across runs** — see `feedback/issue-log.md` CC-031. Root cause not confirmed; code reviewed clean on two separate occasions |
| Distance | Verified — median-of-3 filtered, 80 mm deadband (justified from observed bench noise, not guessed), 10 s heartbeat |
| Thermo | Verified — temperature and humidity, independently deadbanded |
| Buzzer | Implemented — sparse invitation, completion and confirmation patterns; no per-breath beeps; physical 0.3 validation pending |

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

Pixels / Buzzer  <---  Bridge.provide_safe()  <---  command queue  <---  Windows response
```

Full attempt-by-attempt history, including the two abandoned transport hypotheses that preceded
direct LAN, is in `feedback/issue-log.md` (CC-027 through CC-035) and
`handoff/arduino-unoq-bringup-prompt.md` (Stage 3 and Stage 4/B5-A result sections).

## RouterBridge event/command contract

| Direction | Topic | Payload | Product event/command |
| --- | --- | --- | --- |
| MCU → Python | `module_inventory` | 6-bit bitmask | internal diagnostic only |
| MCU → Python | `button_event` | `button_id` (0/1/2) | `button.helpful` / `button.not_helpful` / `button.calibrate_distance` |
| MCU → Python | `knob_event` | intensity, clamped 0–100 | `knob.intensity` |
| MCU → Python | `distance_event` | millimetres, filtered | `distance.mm` |
| MCU → Python | `thermo_temp_event` | centidegrees C | `thermo.celsius` |
| MCU → Python | `thermo_humidity_event` | centipercent RH | `thermo.humidity` |
| Python → MCU | `start_stream` | dummy `int32_t` | readiness handshake, gates all input emission |
| Python → MCU | `pixels_state` | state code 0–5 | `pixels.state` (CALM/LOAD_RISING/OVERLOAD/FOCUS/BREATHING/OFF) |
| Python → MCU | `buzzer_pattern` | pattern code 0–2 | invite / complete / calibration confirmation |
| Python → MCU | `buzzer_once` | dummy `int32_t` | backward-compatible invitation tone |
| Python → MCU | `outputs_clear` | dummy `int32_t` | `outputs.clear` |

Board→Windows event names/units (`distance.mm`, `knob.intensity` 0–100, `thermo.celsius`) remain
unchanged in audit history and are normalized for live scoring into `screen_distance_mean_cm`,
`knob_self_report` 0–10 and `ambient_temperature_mean_c`. Pressing button 2 captures the median of
the most recent 15 seconds as a personal neutral-distance baseline; the proximity cue threshold is
80% of that baseline, with a 25 cm safety floor. Proximity must persist across three evaluations and
30 seconds before an intervention is eligible.

## Known limitations (see `feedback/issue-log.md` for full detail)

- **CC-031** — Knob intermittent across runs, root cause unconfirmed.
- **CC-034** — current transport is not production-safe: requires the backend bound to
  `0.0.0.0:8420` (not the loopback-only default), a manually-added Windows Firewall rule, and a
  hardcoded LAN IP tied to one machine's current address.
- **CC-035** — the forwarding worker is a daemon thread with no verified App Lab shutdown hook;
  anything queued or in flight is lost on Stop, not gracefully drained.
