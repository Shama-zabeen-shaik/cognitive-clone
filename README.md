# Seventh Sense

**A privacy-first, multi-device edge AI system — your Snapdragon-powered cognitive
performance copilot.**

Seventh Sense fuses body, behavior, and environmental signals from a constellation
of Snapdragon-powered devices into a personalized, user-owned digital twin of your
cognitive and physical state — stress, focus, fatigue — and delivers contextual,
local-first interventions to help you recover before you consciously notice you
need to.

## Problem Statement

Modern professionals often experience stress, cognitive overload, and fatigue
well before they consciously recognize it. By the time it's noticed, the
workday's momentum (or the meeting, or the deadline) has already been lost to
it. Existing wellness apps are single-device, cloud-dependent, and blind to the
context around a person — they see a heart-rate number, not the environment,
workload, and behavior that produced it. Seventh Sense is built to close that
gap: a human-state intelligence platform that reasons across multiple
Snapdragon-powered devices, entirely on-device, without shipping raw personal
data anywhere.

This is **not** a medical or diagnostic tool, and **not** an employee
monitoring tool. It is a personal wellness and productivity signal platform,
under the user's own control.

## Architecture at a Glance

Five Snapdragon-powered devices, each with a distinct role:

1. **Snapdragon X Elite laptop (Windows)** — control surface: local scoring,
   local reasoning/orchestration, performance metrics, privacy dashboard;
   packaged as a Windows `.EXE`.
2. **Samsung Galaxy S25 Ultra (Snapdragon 8 Elite)** — phone companion:
   native Android app (`android/`) capturing behavioral/context signals
   (activity, screen/interaction, app usage, notifications, device
   context, optional semantic location), presenting check-ins and
   interventions (nudges, breathing, focus/recovery mode). See
   [`docs/android-module-architecture.md`](docs/android-module-architecture.md).
3. **WRD6100 SKU1 DVT1.1 watch** — body/activity context: activity level,
   stillness duration, motion variability, HR trend and skin temperature
   trend where accessible.
4. **RB3 Gen 2 Vision Kit** — environmental context: lighting level,
   motion/environment load, non-identifying privacy-safe features only.
5. **Arduino UNO Q** — physical intervention layer: ambient pixels, buttons,
   knob, distance/presence sensing, thermo, and an optional buzzer.

See [`docs/architecture.md`](docs/architecture.md) for the full system diagram.

## Repo Layout

| Path | Contents |
|------|----------|
| `apps/` | Per-device applications (Windows control surface, phone companion, watch ingestion, RB3 vision context) |
| `firmware/` | Arduino UNO Q firmware and intervention modules |
| `shared/` | Cross-device schemas, sample synthetic data, and wire protocol docs |
| `models/` | Scoring engine (the fusion/scoring model) |
| `data/` | Canonical ML training data — committed synthetic sample + gitignored raw/interim/processed |
| `docs/` | Architecture, privacy, device integration, and judging docs |
| `scripts/` | Dev setup, demo run, test, and packaging scripts |
| `packaging/` | Windows packaging assets |
| `presentation/` | Demo script, judge Q&A, backup plan |
| `assets/` | Screenshots, diagrams, audio for the demo/README |

## ML Platform (Windows Control Surface)

The Snapdragon X Elite laptop's ML training workflow, inference backend,
simulation layer, and operator dashboard are implemented and runnable today,
ahead of the live Galaxy/RB3/watch/Arduino device integrations. This is the
`apps/windows-control-surface/` app — see
[`docs/ml-workflow.md`](docs/ml-workflow.md) for the full pipeline,
[`docs/dashboard.md`](docs/dashboard.md) for the dashboard, and
[`docs/data-dictionary.md`](docs/data-dictionary.md) for the canonical
schema.

### Quick start

```powershell
# One-time setup: creates the backend venv + installs deps, installs dashboard npm deps
.\scripts\setup-dev.ps1
```

**Backend** (FastAPI ML/inference API, from `apps/windows-control-surface/backend/`):

```powershell
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli serve
```

Serves on `http://127.0.0.1:8420`. API docs at `/docs`.

**Dashboard** (React + Vite, from `apps/windows-control-surface/`, in a second terminal):

```powershell
cd apps\windows-control-surface
npm run dev
```

Opens on `http://localhost:5173`; proxies `/api/*` to the backend.

### Dataset placement

The committed synthetic sample lives at
[`data/sample/demo_cognitive_state.csv`](data/sample/demo_cognitive_state.csv)
(clearly synthetic, with noise/missingness/imbalance — never committed real
sensor data). Place any additional datasets (e.g. a SWELL-KW export) under
`data/raw/` (gitignored) and point `--dataset-path` at them.

### Model training

```powershell
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli validate-data --dataset-path ..\..\..\data\sample\demo_cognitive_state.csv --adapter generic_canonical_csv
.venv\Scripts\python.exe -m app.cli train --dataset-path ..\..\..\data\sample\demo_cognitive_state.csv --adapter generic_canonical_csv
```

Trains LogisticRegression, RandomForest, and XGBoost for all three targets
(`overload_binary`/`fatigue_binary`/`focus_decline_binary`), registers every
model, and auto-activates the best per target — or drive the same flow from
the dashboard's **ML Training** page. Or via the API:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8420/api/v1/training/run -ContentType "application/json" -Body (@{
  dataset_path = (Resolve-Path "data\sample\demo_cognitive_state.csv").Path
  adapter = "generic_canonical_csv"
} | ConvertTo-Json)
```

### Simulation

```powershell
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli simulate --scenario rising_context_switch_overload
```

Or start/stop from the dashboard's Live State page, or `POST
/api/v1/simulation/start` with `{"scenario": "<key>"}`. Eight deterministic
scenarios are available — see
[`apps/windows-control-surface/backend/configs/simulation_scenarios.yaml`](apps/windows-control-surface/backend/configs/simulation_scenarios.yaml).
All simulated data is visibly labeled as such throughout the API and
dashboard (`source_mode: simulated`).

### Windows notes

The backend and dashboard run as native Windows processes (no Docker
required). The ML platform currently runs CPU-only inference
(`SklearnBackend`); ONNX Runtime / Qualcomm NPU backends are explicit,
non-functional placeholders pending a verified QUAD `convert_model` /
`profile_workload` integration — see
[`docs/edge-first-architecture.md`](docs/edge-first-architecture.md).

### Test commands

```powershell
.\scripts\run-tests.ps1
```

Or individually: `apps\windows-control-surface\backend\.venv\Scripts\python.exe -m pytest -q`
and `apps\windows-control-surface\backend\.venv\Scripts\python.exe -m ruff check .`
(backend), `npx tsc -b --noEmit`, `npx eslint . --ext .ts,.tsx`, and `npm run build`
(dashboard, from `apps/windows-control-surface/`).

### Limitations

See [`docs/privacy-and-limitations.md`](docs/privacy-and-limitations.md) for
the full statement. In short: these are probabilistic wellness/productivity
signals, not medical diagnoses; the committed sample dataset is synthetic;
public datasets (e.g. SWELL-KW) may not match real deployment conditions;
and no NPU execution is claimed — inference runs on CPU today.

### Privacy statement

Only derived, non-identifying features are ever stored (never raw
audio/video/message content); training data uses pseudonymous participant
IDs, never names. Delete all local ML platform data with:

```powershell
apps\windows-control-surface\backend\.venv\Scripts\python.exe -m app.cli delete-local-data --confirm
```

See [`PRIVACY.md`](PRIVACY.md) and
[`docs/privacy-and-limitations.md`](docs/privacy-and-limitations.md) for the
full policy.

## Phone Companion (Android)

Native Android app (`android/`, Kotlin/Jetpack Compose, package
`com.cognitiveclone.phone`) that talks to the *same* laptop backend above
over its own WebSocket channel — see
[`docs/android-module-architecture.md`](docs/android-module-architecture.md)
for the module map and
[`docs/protocol/android-device-protocol.md`](docs/protocol/android-device-protocol.md)
for the wire protocol. Built and fully tested (203 unit tests) without a
physical phone connected; see
[`docs/android-real-device-validation.md`](docs/android-real-device-validation.md)
for exactly what's verified vs. still deferred to real hardware.

### Try it without a phone

```powershell
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli serve
```

```powershell
apps\windows-control-surface\backend\.venv\Scripts\python.exe `
    scripts\simulate_phone_client.py --host 127.0.0.1 --port 8420 --scenario full-demo
```

Open the dashboard's **Phone Device** page (`/#/phone`) to watch the
simulated phone register, stream events, and respond to dispatched
commands live. See [`docs/demo-phone-flow.md`](docs/demo-phone-flow.md).

### Set up a real phone

```powershell
.\scripts\setup_android.ps1
```

Builds the debug APK, installs it, configures `adb reverse`, grants what
it legally can via ADB, and prints a readiness report — see
[`docs/android-permission-matrix.md`](docs/android-permission-matrix.md)
and [`docs/android-troubleshooting.md`](docs/android-troubleshooting.md).
`.\scripts\cleanup_android.ps1` reverses it. `.sh` equivalents exist for
non-Windows hosts.

## Status

Private repo — will be made public at final hackathon submission.

## Team

<!-- TODO: add team member names + emails -->

- **Shama Zabeen Shaik** — Team Lead (shamazab@qti.qualcomm.com)
- Dilshath Shaik (dilshath@qti.qualcomm.com)
- Manasa Bhupathiraju (mbhupath@qti.qualcomm.com)
- Gerard Louis Recinto (grecinto@qti.qualcomm.com)

<!-- TODO: confirm final roster and emails before public submission -->

## License

MIT — see [`LICENSE`](LICENSE).
