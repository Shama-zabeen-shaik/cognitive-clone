# Arduino UNO Q live validation - 2026-08-05

This report records observed physical-device evidence. It is deliberately
separate from simulation and automated-test evidence.

## Setup

- Device: Arduino UNO Q, device ID `unoq-01`
- Board application: `seventh-sense-sensors`
- Transport: board-side App Lab Python to the Windows control surface over LAN
- Backend: `0.0.0.0:8420`
- Source mode: `live`
- Validation interval: 2026-08-05 18:47:15-18:50:35 UTC

## Captured events

| Signal | Count | Observed range |
|---|---:|---:|
| `thermo.celsius` | 12 | 23.76-29.91 C |
| `thermo.humidity` | 11 | 51.88-61.86 %RH |
| `knob.intensity` | 80 | 0-74 |
| `button.helpful` | 4 | pressed |
| `button.not_helpful` | 5 | pressed |

Total events in the validation interval: 112.

## Verified behavior

- Events were persisted with `device_type=arduino` and `source_mode=live`.
- Temperature entered the canonical model window as
  `ambient_temperature_mean_c`.
- Knob input was converted from 0-100 to a 0-10 check-in value. During the
  run, the rolling value observed by the model was 4.62/10.
- Helpful and not-helpful events reached the backend and remained excluded
  from state-model features. With no active intervention, they were not
  incorrectly attached to an outcome record.
- All three active targets recomputed after live events. One observed state
  was `steady`, with cognitive load 41.71, fatigue risk 10.06, and focus
  stability 68.65. These are synthetic-baseline outputs, not real-world
  accuracy evidence.
- The batch response returned a `pixels_state` command. The operator observed
  all Pixels illuminate, confirming the physical command-return path.
- A direct WebSocket validation reported one server-side live connection.
- After final backend corrections, the knob uses the latest setting, distance
  produces mean/minimum/too-close ratio, and dashboard confidence represents
  observed feature coverage rather than merely counting active models.

## Distance evidence

The same physical device history contains live distance heartbeats around
569-574 mm from an earlier run on 2026-08-05. The latest validation interval
did not emit a distance reading. The normalization and too-close calculation
are covered by automated tests; a short final physical proximity sweep should
be included in the recorded competition demo.

## Verification commands

```powershell
Invoke-RestMethod http://127.0.0.1:8420/api/v1/system/status
Invoke-RestMethod "http://127.0.0.1:8420/api/v1/signals/history?minutes=5&device_id=unoq-01"
Invoke-RestMethod http://127.0.0.1:8420/api/v1/signals/model-inputs
Invoke-RestMethod http://127.0.0.1:8420/api/v1/dashboard/current-state
```

## Automated verification

Backend suite after the Arduino semantic corrections: 52 tests passed. Ruff,
frontend type checking, frontend linting, and the production frontend build
also passed. The dashboard is served by the backend at
`http://127.0.0.1:8420/`, so the release path no longer depends on a separate
Vite preview server.
