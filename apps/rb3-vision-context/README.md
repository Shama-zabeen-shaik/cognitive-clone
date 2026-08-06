# RB3 Vision Context — RB3 Gen 2 Vision Kit

Environmental context from the RB3 Gen 2 Vision Kit: lighting level,
motion/environment load, and coarse posture-proxy signals — non-identifying,
privacy-safe features only. No face recognition. No raw video storage or
transmission by default (or ever, in this implementation).

**Status:** Mock path fully operational. Real hardware: not started (no
verified camera device path, vision-pipeline SDK, or NPU binding exists —
see `docs/hardware-notes.md`).

## Privacy architecture

Every frame passes through a strict **CAPTURE → DERIVE → DISCARD** loop
before anything leaves the device (see `docs/privacy-model.md`). No pixel
data, image buffer, or biometric identifier is ever created, stored, or
transmitted by this module. The dashboard displays this architecture
explicitly so it is never mistaken for a raw-video pipeline.

## Quick start (simulated demo)

```powershell
# 1. Start the backend (in one terminal)
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli serve

# 2. Run the mock RB3 demo (in another terminal)
.\scripts\demo-rb3.ps1 -Scenario rising_slouch_low_light

# 3. Open the dashboard
# http://localhost:5173/#/rb3
```

## Available scenarios

| Scenario | Description |
|----------|-------------|
| `stable_desk_work` | Steady lighting, low motion, person present |
| `rising_slouch_low_light` | Ambient light drops while posture-proxy score rises — early-warning pattern |
| `bright_room_high_motion` | Bright room, high motion/restlessness |
| `person_leaves_desk` | Presence drops mid-session |
| `person_returns` | Presence returns after being away |
| `lens_obstructed` | Near-zero lux — lens-obstruction heuristic fires |
| `low_confidence_no_presence` | No one present — confidence stays low throughout |
| `capture_paused_by_user` | User pauses capture mid-session |
| `intermittent_connection` | Connection drops and reconnects — offline queue replays |
| `offline_queue_replay` | Events queued offline, replayed in order |
| `duplicate_event` | Server deduplicates correctly |
| `sequence_gap` | Server logs diagnostic, accepts for replay |
| `recalibrate_baseline_command` | RECALIBRATE_BASELINE command resets baseline |

## Architecture

```
MockRb3Stream / RealRb3AdapterStub
    ↓ FramePipeline.process()  [CAPTURE → DERIVE → DISCARD]
    ↓ Rb3Transport (mock / direct_backend / stub)
    ↓ WS /api/v1/devices/rb3/ws
Rb3DeviceChannel (backend)
    ↓ LiveStateService.ingest_events()
    ↓ /api/v1/live WebSocket hub
React dashboard (/#/rb3)
```

## Source layout

```
src/
  models.py                — re-exports backend protocol types
  capabilities.py           — capability discovery and state
  frame_pipeline.py         — CAPTURE → DERIVE → DISCARD privacy core
  feature_extractor.py      — rolling feature extraction (windowed)
  baseline.py                — environmental/posture baseline engine
  offline_queue.py          — bounded offline event queue
  transport.py               — Rb3Transport abstraction + implementations
  mock_rb3_stream.py         — deterministic mock scenarios
  command_handler.py        — control-command lifecycle (pause/resume/recalibrate)
  real_rb3_adapter_stub.py — honest stub for unverified real hardware
  metrics.py                 — latency and performance metrics
  exporter.py                 — redacted diagnostics export
  cli.py                       — CLI entry point

tests/
  test_frame_pipeline.py
  test_feature_extractor.py
  test_baseline.py
  test_offline_queue.py
  test_command_handler.py
  (backend: tests/test_rb3_channel.py)

docs/
  privacy-model.md            — CAPTURE → DERIVE → DISCARD architecture detail
  hardware-notes.md          — capability table, real hardware status
  integration-contract.md   — protocol, schemas, reliability
```

## Tests

```powershell
# RB3-vision-context unit tests
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m pytest ..\..\rb3-vision-context\tests -q --asyncio-mode=auto

# Backend tests including RB3 channel
.venv\Scripts\python.exe -m pytest -q
```

## Real hardware

Real RB3 Gen 2 Vision Kit access is not configured until verified tooling
is available. See `docs/hardware-notes.md`.

Run `.\scripts\check-rb3-readiness.ps1` for the current readiness report.

## Privacy

- No raw video/image frames are ever persisted or sent to the backend
- Only derived features (lux, motion load, presence ratio, posture-proxy
  scores, quality scores) leave the device
- No face recognition, no biometric identification
- No employee-surveillance framing, no emotion/mood inference, no
  productivity scoring
- User-controllable capture pause (`PAUSE_CAPTURE` / `RESUME_CAPTURE`)
- No diagnosis, no medical claims
- See `docs/privacy-model.md` and `../../docs/privacy-and-limitations.md`
