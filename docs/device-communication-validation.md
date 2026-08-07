# Device communication validation

Validated on 2026-08-06 with the Snapdragon X Elite laptop as the local hub.
This is a transport and event-contract report, not a claim that every physical
device is currently feature-complete.

## Repo and module audit

- Repository: `cognitive-clone`
- Validation branch: `feature/device-story-validation`
- Branch base includes current `main` plus the existing RB3 integration commits.
- Modules inspected: `apps/windows-control-surface`, `apps/phone-companion`,
  `apps/watch-ingestion`, `apps/rb3-vision-context`, `firmware/arduino-unoq`,
  `android`, `shared/schemas`, and `shared/protocol`.

The worktree already contained an in-progress multi-device integration before
this validation. Those changes were preserved; the validation did not reset or
overwrite them.

## Endpoint inventory

The current bench laptop address is `192.168.1.81`; replace it if DHCP changes.

| Path | Endpoint | Direction | Mode/fallback | Connection evidence |
| --- | --- | --- | --- | --- |
| Watch | `ws://<laptop>:8420/api/v1/devices/watch/ws` | Bidirectional | direct Wi-Fi, relay/mock fallback | registration, heartbeat, feature timestamp, sequence, command ack |
| RB3 | `ws://<laptop>:8420/api/v1/devices/rb3/ws` | Bidirectional | direct Wi-Fi, mock fallback | registration, heartbeat, feature timestamp, sequence, command ack |
| Phone | `ws://<laptop>:8420/api/v1/devices/phone/ws` | Bidirectional | Wi-Fi/Bluetooth, protocol simulator fallback | registration, heartbeat, event timestamp, sequence, command ack |
| Arduino input | `http://<laptop>:8420/api/v1/signals/batch` | Board to laptop | live HTTP, UI-only fallback still incomplete | accepted live rows and fresh `unoq-01` timestamp |
| Arduino output | `http://<board>:8765/health` and `POST /command` | Laptop to board | physical only | health plus physical Pixels/buzzer result |
| Dashboard | `ws://<laptop>:8420/api/v1/live` | Laptop to browser | live hub | topic envelope and WebSocket client count |

Useful REST state endpoints:

- `GET /health`
- `GET /api/v1/system/status`
- `GET /api/v1/dashboard/current-state`
- `GET /api/v1/devices/watch/state`
- `GET /api/v1/devices/rb3/state`
- `GET /api/v1/devices/phone/state`
- `GET /api/v1/signals/history?device_id=<id>`

## Shared event contract

Device wire protocols include session tokens, sequence numbers, event IDs,
offline queues, and acknowledgement frames. The laptop maps them to the shared
semantic envelope before projecting numeric values into `LiveSignalEvent` rows.

```json
{
  "schema_version": "1.0",
  "timestamp": "2026-08-06T22:41:16.611897Z",
  "source": "watch",
  "event_type": "watch_feature_frame",
  "payload": {},
  "source_mode": "live"
}
```

The canonical schema is
[`../shared/schemas/sensor_event.schema.json`](../shared/schemas/sensor_event.schema.json).
Supported semantic event types are:

| Event type | Minimum expected payload |
| --- | --- |
| `watch_feature_frame` | activity/movement plus available HR or wrist-temperature trends; signal quality and baseline maturity |
| `rb3_context_frame` | presence, motion load, posture proxy, uncalibrated brightness; `raw_frame_retained: false` |
| `arduino_workspace_frame` | one or more of proximity, temperature, humidity, knob/pixel state; unit and calibration state |
| `arduino_feedback_frame` | helpful/not-helpful or knob preference, correlation ID |
| `phone_buddy_prompt_state` | offered/accepted/declined/dismissed state, correlation ID |
| `phone_breathing_state` | started/phase/completed/cancelled state, correlation ID |
| `intervention_command` | target, support mode, consent requirement, duration, correlation ID |
| `cognitive_state_update` | probabilistic scores, confidence breakdown, fresh modalities, orchestration state |

Current transport-to-semantic mappings are recorded in
[`../shared/protocol/websocket-events.md`](../shared/protocol/websocket-events.md).
The scalar backend schema remains `LiveSignalEvent`; it is a normalized
projection, not a competing device envelope.

## Live timeline contract

[`../shared/schemas/live_timeline_event.schema.json`](../shared/schemas/live_timeline_event.schema.json)
defines the timeline model and these verified-only events:

- `watch_shift_detected`
- `rb3_context_received`
- `arduino_workspace_received`
- `laptop_context_fusion_complete`
- `buddy_prompt_sent`
- `phone_breathing_started`
- `arduino_breathing_started`
- `user_feedback_received`
- `recovery_logged`

The corresponding state vocabulary is `normal`, `shift_noticed`,
`gathering_context`, `support_recommended`, `waiting_acceptance`,
`guided_breathing_active`, `ambient_only_active`, and `recovery_complete`.
The current dashboard already exposes a coarser orchestration phase and live
evidence, but it does **not yet persist and expose this full timeline**. That is
a known implementation gap, not something to fake during the demo.

## Physical communication results

Snapshot at approximately 2026-08-06 22:43 UTC:

| Device/path | Result | Evidence | Interpretation |
| --- | --- | --- | --- |
| Laptop backend | PASS | `/health` returned `ok`; database and dashboard hub healthy | Local hub operational |
| Dashboard receiver | PASS | Six browser/device hub connections observed; `dashboard.state` contract covered by test | Dashboard transport operational |
| Phone events | PASS | Live Wi-Fi heartbeat and feature events remained fresh | Phone is a live contributing modality |
| Phone command round trip | PASS | PING `bbc1ce4c-deaf-4a82-86b1-849331c7e8ea` acknowledged `ACCEPTED`; about 338 ms dispatch-to-ack | Bidirectional phone channel works |
| Arduino sensor input | PASS | `unoq-01` posted live `distance.mm`, `thermo.celsius`, and `thermo.humidity` rows | Board-to-laptop sensing works |
| Arduino output | FAIL | TCP/health check on board port 8765 unavailable | Pixels/buzzer orchestration is not verified |
| RB3 heartbeat/control | PARTIAL PASS | Heartbeats arrived; pause/resume completed in about 177 ms and 105 ms | Bidirectional control channel works |
| RB3 context frames | FAIL | `last_feature_at` remained null | Heartbeat-only; not a contributing modality |
| Watch installation | PASS | Galaxy Watch 7 package `com.cognitiveclone.watch` version 0.4.3 (code 8) present | Correct app build installed |
| Watch sensing in this run | FAIL | Last Watch feature was stale and Wi-Fi ADB changed to offline during probing | Do not call the Watch live until features resume |

Earlier physical acceptance in the same integration session verified the Watch
streaming heart rate and wrist temperature and acknowledging a guided-breathing
start/stop. This run still fails freshness, so the dashboard is correct to mark
the Watch stale.

## How to verify each path

### Laptop and dashboard

```powershell
Invoke-RestMethod http://127.0.0.1:8420/health
Invoke-RestMethod http://127.0.0.1:8420/api/v1/system/status
Invoke-RestMethod http://127.0.0.1:8420/api/v1/dashboard/current-state
```

Pass when the backend is healthy, the live hub is connected, `cloud_calls` is
zero, and only devices with feature age at or below the freshness threshold are
listed as active. The frontend labels `source_mode` as `LIVE`, `SIMULATED DATA`,
or `RECORDED`.

### Watch

1. Keep the Watch and laptop on the same non-isolated Wi-Fi network.
2. Confirm the Watch endpoint is
   `ws://<laptop>:8420/api/v1/devices/watch/ws` in the hidden service panel.
3. Open the Watch app and keep sensing active.
4. Poll `GET /api/v1/devices/watch/state` twice. Pass only when
   `connected=true`, heartbeat and `last_feature_at` advance, sequence increases,
   and `source_mode=live`.
5. Dispatch one short breathing command, confirm the on-watch screen/haptic,
   stop it on the Watch, and confirm a terminal acknowledgement.

If `connected` is false while the app is running, verify the Watch still has a
Wi-Fi address and can reach laptop port 8420. ADB being listed is not proof that
the app WebSocket is healthy.

### RB3

1. Poll `GET /api/v1/devices/rb3/state` twice.
2. Pass transport when heartbeats advance and pause/resume commands return
   `COMPLETED`.
3. Pass sensing only when `last_feature_at` and `last_sequence_number` advance
   and the dashboard receives RB3-derived context.
4. Inspect the RB3 service journal when heartbeat works but features do not.

The current failure is in capture startup after the Qualcomm pose/HTP path
initializes; the camera recorder closes before a video track starts. Do not
substitute the heartbeat for `rb3_context_received`.

### Arduino UNO Q

1. Poll `GET /api/v1/signals/history?device_id=unoq-01` and verify new live
   `distance.mm`, `thermo.celsius`, and `thermo.humidity` rows.
2. Treat distance as an uncalibrated proximity estimate. Plausibility alone is
   not calibration.
3. Check `http://<board>:8765/health`.
4. Send a low-brightness Pixels command, observe the physical output, then
   clear outputs. Keep the buzzer disabled in meeting-safe mode.

Input is live even when the separate output command server is unavailable;
show these as two distinct capabilities.

### Phone

1. Poll `GET /api/v1/devices/phone/state` twice and verify heartbeat, event time,
   and sequence advance with `connection_mode=wifi`.
2. POST `{"commandType":"PING"}` to `/api/v1/devices/phone/commands` and poll
   `/api/v1/devices/phone/commands/<command-id>`.
3. Pass bidirectional transport only when the real phone returns a terminal
   acknowledgement.
4. For guided breathing, confirm that the prompt requires user acceptance and
   that start/cancel acknowledgements match the visible phone state.

## Fallbacks

Fallbacks use the same laptop paths and must remain visibly simulated.

```powershell
# Watch
.\scripts\demo-watch.ps1 -Scenario rising_load_low_activity

# RB3
.\scripts\demo-rb3.ps1 -Scenario rising_slouch_low_light

# Phone protocol client (run from backend directory)
.venv\Scripts\python.exe scripts\simulate_phone_client.py --host 127.0.0.1 --port 8420 --scenario full-demo

# Whole-system dashboard scenario (run from backend directory)
.venv\Scripts\python.exe -m app.cli simulate --scenario rising_context_switch_overload
```

There is no verified physical-output Arduino simulator yet. Use a dashboard
explanation labeled simulated; do not claim the Pixels changed physically.

## Common failure states

| Symptom | Likely cause | Required response |
| --- | --- | --- |
| Device says connected but dashboard shows stale | Heartbeats continue without accepted feature frames, or event age exceeded threshold | Inspect `last_feature_at` and sequence; keep it non-contributing |
| Watch repeatedly drops | Wear OS Wi-Fi lifecycle, network roaming/isolation, wrong laptop address, or app socket retry | Wake app, verify Wi-Fi IP and endpoint, then confirm advancing frames |
| RB3 heartbeat but no context | Camera/RecorderClient pipeline did not start | Fix camera pipeline; use explicit simulated RB3 fallback meanwhile |
| Arduino inputs live but outputs fail | New App Lab Python command server is not deployed/running or port 8765 is blocked | Deploy app, pass `/health`, verify Pixels, then enable orchestration |
| Phone command remains pending | Stale session, reconnect race, or app handler absent | Reconnect and repeat PING before a support command |
| Implausible distance | Proximity target/angle or calibration mismatch | Label uncalibrated, suppress comfort judgment if outside validated range |
| Mixed real and simulated data | Per-device fallback active | Preserve per-event mode; never collapse the page to a misleading `LIVE` badge |

## Remaining gaps and next actions

1. Stabilize Watch Wi-Fi/background reconnection and re-run an advancing-frame
   plus breathing start/cancel acceptance test.
2. Repair RB3 camera RecorderClient startup, then verify real posture/presence
   frames and on-device discard.
3. Deploy the current Arduino App Lab Python/sketch pair, expose port 8765 on
   the trusted LAN, and physically verify Pixels breathing/clear commands.
4. Persist and expose the shared live timeline model; measure WebSocket latency
   per device instead of relying only on command spot checks.
5. Add an explicit calibration state to Arduino events and suppress precise
   distance-based guidance until calibration passes.
6. Rehearse the all-real path, then rehearse each per-device fallback with its
   source badge visible.
