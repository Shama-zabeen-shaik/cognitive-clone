# Demo: Phone Companion Flow

Two ways to demonstrate the phone <-> laptop integration, matching
[`demo-mode-vs-live-mode.md`](demo-mode-vs-live-mode.md)'s two-mode
principle. Both exercise the exact same server code path
(`app/api/devices.py` / `app/services/device_channel.py`) — the simulator
is not a separate mock server, it's a stand-in client speaking the real
protocol (see
[`android-real-device-validation.md`](android-real-device-validation.md)
for exactly what that does and does not prove).

## Prerequisites (both paths)

```powershell
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli serve
```

Backend on `http://127.0.0.1:8420`. In a second terminal:

```powershell
cd apps\windows-control-surface
npm run dev
```

Dashboard on `http://localhost:5173` — open the **Phone Device** page
(`/#/phone`).

## Path A — simulated phone client (no hardware required)

```powershell
apps\windows-control-surface\backend\.venv\Scripts\python.exe `
    scripts\simulate_phone_client.py --host 127.0.0.1 --port 8420 --scenario full-demo
```

What to point out live on the Phone Device dashboard page while this runs:

1. **Status panel** flips to `connected: yes` with a `device_id`/
   `session_id` as soon as the `register` frame is acked.
2. **Synchronization panel** updates (`last_heartbeat`, `last_event_at`,
   `last_sequence_number`) as events stream in.
3. **Developer Controls** — dispatch `Show nudge` or `Start breathing`;
   the simulator's `commands` scenario acks it and the **Recent dispatched
   commands** table updates live over `WS /api/v1/live`
   (`device.command_ack`), no page refresh needed.
4. **Simulate disconnection** — forces the socket closed server-side; the
   simulator's own reconnect-with-backoff logic (mirroring
   `ReconnectBackoff` in `core:common`) reconnects and re-registers,
   visible as `connected` flipping back to `yes`.
5. **View latest context** pulls the last 15 minutes of ingested signals
   via `GET /signals/history` to show the events actually landed in the
   same store the ML platform reads from.

Individual scenarios (`--scenario register|events|duplicate|commands|checkin|offline-sync`)
isolate one behavior at a time — `duplicate` demonstrates dedup-by-`eventId`,
`offline-sync` demonstrates the queue-and-replay path after a forced
disconnect.

## Path B — real Android phone (once connected)

1. `./scripts/setup_android.ps1` (or `.sh`) from the repo root — builds,
   installs, configures `adb reverse tcp:8420 tcp:8420`, grants what it
   legally can, and prints a readiness report. See
   [`android-permission-matrix.md`](android-permission-matrix.md) for what
   "legally can" means per capability.
2. Complete any "Manual action required" steps the script's report lists
   (notification listener access, usage access, battery optimization
   exemption — each needs one tap in Settings).
3. On the phone: Onboarding -> grant/skip permissions -> Connection screen
   shows `connected`. (The setup script's dev deep link already starts the
   sensing session, so this may already show as running.)
4. Same dashboard **Phone Device** page as Path A — identical status/sync/
   capability panels, same Developer Controls, same live command-ack
   updates. This is intentional: the dashboard has no idea whether it's
   talking to the simulator or a real phone, which is the point of testing
   the protocol against the simulator first.
5. Trigger a check-in or intervention from the phone itself (not the
   dashboard) to demonstrate the phone -> laptop direction end-to-end, and
   `./scripts/cleanup_android.ps1`/`.sh` afterward to leave the device in a
   clean state.

## What this demo does *not* claim

Neither path claims real behavioral sensing signal quality — the
simulator's payloads are synthetic by construction
(`source_mode` equivalent is implicit: everything from
`simulate_phone_client.py` is clearly a script, never presented as sensor
data), and Path B has not been run against physical hardware in this
project as of this writing (see
[`android-real-device-validation.md`](android-real-device-validation.md)).
What both paths do prove is the full transport, auth, reliability, and
command-dispatch contract between phone and laptop, independent of which
concrete phone (real or simulated) is on the other end.
