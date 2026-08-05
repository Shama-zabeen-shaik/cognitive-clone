# seventh-sense-sensors

The production Seventh Sense App Lab project: one unified sketch + board-side Python app
initializing all six confirmed Modulino modules, streaming real sensor events to the Windows
backend, and exposing (but not yet driven by) output commands for Pixels and Buzzer.

**Not yet exported/vendored as a `.zip`**, unlike `stage2-notify-test`/`stage3-roundtrip-test`
above it in this directory. Those were frozen the moment they passed, because each was a narrow,
complete proof of one mechanism. This app is still active development — Knob reliability and
Windows→board control are both open — so freezing it now would misrepresent it as done. It will be
exported, vendored, committed, and recovery-tested the same way once it reaches a stable point.

## Status, 2026-08-05

Board→Windows event ingestion **complete and verified**. Windows→board command dispatch and
canonical feature-name/unit alignment with the scoring pipeline are **not yet integrated** — do not
describe this app as a finished Arduino integration.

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

Pixels / Buzzer  <---  Bridge.provide_safe() registered  <---  (no caller yet - open, CC-033)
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
| Python → MCU | `pixels_state` | state code 0–5 | `pixels.state` (CALM/LOAD_RISING/OVERLOAD/FOCUS/BREATHING/OFF) — **not yet called from Windows** |
| Python → MCU | `buzzer_once` | dummy `int32_t` | `buzzer.once` — **not yet called from Windows** |
| Python → MCU | `outputs_clear` | dummy `int32_t` | `outputs.clear` — **not yet called from Windows** |

Board→Windows event names/units (`distance.mm`, `knob.intensity` 0–100, `thermo.celsius`) are
accepted by the backend's ingestion schema but are **not yet aligned** to the canonical
feature-schema names the scoring pipeline actually reads (e.g. `screen_distance_mean_cm` in
centimetres, `knob_self_report` on a 0–10 scale) — see CC-032. Events currently arrive but do not
yet influence any score.

## Known limitations (see `feedback/issue-log.md` for full detail)

- **CC-031** — Knob intermittent across runs, root cause unconfirmed.
- **CC-032** — signal names/units not yet aligned to canonical scoring features.
- **CC-033** — Windows→board command dispatch not yet built.
- **CC-034** — current transport is not production-safe: requires the backend bound to
  `0.0.0.0:8420` (not the loopback-only default), a manually-added Windows Firewall rule, and a
  hardcoded LAN IP tied to one machine's current address.
- **CC-035** — the forwarding worker is a daemon thread with no verified App Lab shutdown hook;
  anything queued or in flight is lost on Stop, not gracefully drained.
