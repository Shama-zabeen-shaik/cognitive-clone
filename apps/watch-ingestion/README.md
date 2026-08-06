# Watch Ingestion — WRD6100 SKU1 DVT1.1

Body/activity context ingestion from the WRD6100 watch: activity level,
stillness duration, motion variability, HR trend, and skin-temperature trend
where accessible. No diagnosis, no medical claims.

**Status:** Mock path fully operational. Real hardware: not started (no
verified SDK binding exists — see `docs/hardware-notes.md`).

## Quick start (simulated demo)

```powershell
# 1. Start the backend (in one terminal)
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli serve

# 2. Run the mock watch demo (in another terminal)
.\scripts\demo-watch.ps1 -Scenario rising_load_low_activity

# 3. Open the dashboard
# http://localhost:5173/#/watch
```

## Available scenarios (18 total)

| Scenario | Description |
|----------|-------------|
| `stable_focus` | Stable baseline, steady HR |
| `rising_load_low_activity` | HR rising while activity stays low — early-warning pattern |
| `exercise_hr_increase` | Elevated HR with HIGH activity (different from low-activity HR rise) |
| `prolonged_stillness` | Unusually long stillness |
| `movement_reset_success` | Still → movement break detected |
| `breathing_recovery` | HR drops after breathing intervention |
| `poor_hr_quality` | HR signal degrades gracefully |
| `hr_unavailable` | Only motion features emitted |
| `skin_temp_unavailable` | HR and motion still emitted |
| `low_battery` | Reduced sampling mode |
| `watch_removed` | Wear detection fires |
| `intermittent_connection` | Offline queue replays on reconnect |
| `offline_queue_replay` | Ordered replay after reconnect |
| `duplicate_event` | Server deduplicates correctly |
| `sequence_gap` | Server logs diagnostic, accepts for replay |
| `stale_command` | Expired command rejected |
| `user_snoozed` | Commands suppressed during snooze |
| `false_alarm_feedback` | User feedback propagates to backend |

## Architecture

```
MockWatchStream / RealWatchAdapterStub
    ↓ WatchTransport (mock / mobile_relay / direct_backend / stub)
    ↓ WS /api/v1/devices/watch/ws
WatchDeviceChannel (backend)
    ↓ LiveStateService.ingest_events()
    ↓ /api/v1/live WebSocket hub
React dashboard (/#/watch)
```

## Source layout

```
src/
  models.py              — re-exports backend protocol types
  capabilities.py        — capability discovery and state
  feature_extractor.py   — rolling feature extraction (30s/2min/5min windows)
  baseline.py            — personal baseline engine (median/MAD/EWMA)
  offline_queue.py       — bounded offline event queue
  transport.py           — WatchTransport abstraction + 4 implementations
  mock_watch_stream.py   — 18 deterministic mock scenarios
  command_handler.py     — intervention command lifecycle
  haptic_renderer.py     — HapticSimulator + timeline builders
  intervention_engine.py — (see command_handler.py)
  mobile_relay.py        — phone relay abstraction
  real_watch_adapter_stub.py — honest stub for unverified hardware
  metrics.py             — latency and performance metrics
  exporter.py            — redacted diagnostics export
  cli.py                 — CLI entry point

tests/
  test_baseline.py
  test_feature_extractor.py
  test_offline_queue.py
  test_intervention_engine.py
  (backend: tests/test_watch_channel.py)

docs/
  hardware-notes.md      — capability table, real hardware status
  integration-contract.md — protocol, schemas, reliability
  recovery-modes.md      — all 7 recovery modes
```

## Tests

```powershell
# Watch-ingestion unit tests (74 tests)
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m pytest ..\..\..\apps\watch-ingestion\tests -q --asyncio-mode=auto

# Backend tests including watch channel (60 tests)
.venv\Scripts\python.exe -m pytest -q
```

## Real hardware

Real WRD6100 access is not configured until verified tooling is available.
See `docs/hardware-notes.md` and `docs/watch-real-device-validation.md`.

Run `.\scripts\check-watch-readiness.ps1` for the current readiness report.

## Privacy

- No raw physiological streams are persisted or sent to the backend
- Only derived features (trends, relative values, quality scores) leave the watch
- No diagnosis, no medical claims
- User-owned baseline engine with explicit freeze rules
- Local data deletion supported
- See `docs/privacy.md`
