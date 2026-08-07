# Seventh Sense

Seventh Sense is a privacy-first, multi-device cognitive wellness system. A Snapdragon X Elite laptop fuses derived signals from a Galaxy phone, Galaxy Watch 7, Qualcomm RB3 Gen 2, and Arduino UNO Q into one local state, explains what is contributing, and coordinates user-approved recovery actions.

The complete implementation lives on `main`: the new user dashboard, local FastAPI inference backend, developer control surface, Android phone and Watch apps, RB3 vision/context service, Arduino sensing and ambient-response package, shared protocols, models, tests, and documentation.

> Seventh Sense produces probabilistic wellness and productivity signals. It is not a medical device, diagnostic system, or employee-monitoring tool.

## Download and run

### Option 1: Git

```powershell
git clone --branch main --single-branch https://github.com/Shama-zabeen-shaik/cognitive-clone.git
cd cognitive-clone
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

### Option 2: ZIP

1. Open the GitHub repository and select **Code -> Download ZIP**.
2. Extract the ZIP and open PowerShell in the extracted `cognitive-clone` folder.
3. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

That is the only setup file a developer needs to run. It is idempotent and safe to rerun.

The script:

- installs missing Python 3.11 and Node.js 22 prerequisites through `winget` when available;
- creates the backend virtual environment and installs Python dependencies;
- installs the new dashboard and developer-control-surface dependencies;
- configures the backend for the laptop's current Wi-Fi address;
- creates the Windows Firewall rule used by device telemetry;
- builds the phone and Watch APKs when Android Studio/JDK are configured;
- generates a network-specific Arduino App Lab ZIP;
- writes every device endpoint to `artifacts/setup/device-endpoints.txt`;
- starts the backend and new dashboard, then opens the dashboard.

After setup:

- Dashboard: `http://127.0.0.1:4177`
- Backend health: `http://127.0.0.1:8420/health`
- API documentation: `http://127.0.0.1:8420/docs`

Useful variants:

```powershell
.\setup.ps1 -CheckOnly                 # verify without changing anything
.\setup.ps1 -NoStart                   # install/build only
.\setup.ps1 -RunTests                  # install, validate, and start
.\setup.ps1 -LanIp 192.168.1.50        # override LAN auto-detection
.\setup.ps1 -Stop                      # stop services launched by setup.ps1
```

## What is included

| Module | Main-branch implementation | Transport |
| --- | --- | --- |
| New experience dashboard | `apps/seventh-sense-experience/` - NOW, EVENTS, INSIGHTS, settings, device cards, support actions, and live/simulated provenance | Backend live WebSocket and REST |
| Windows backend | `apps/windows-control-surface/backend/` - ingestion, normalization, local storage, scoring, confidence, explanations, orchestration, simulation, and model training | FastAPI on TCP 8420 |
| Developer control surface | `apps/windows-control-surface/` - device diagnostics, ML workflows, and operator views | REST/WebSocket |
| Galaxy phone | `android/app/` plus the modular `android/core`, `data`, `domain`, and `feature-*` graph | Direct Wi-Fi, USB/ADB, or Bluetooth |
| Galaxy Watch 7 | `android/watch-app/` - motion, processed heart-rate trend, wrist-temperature trend, quality/battery context, and haptic guidance | Direct Wi-Fi WebSocket |
| RB3 Gen 2 | `apps/rb3-vision-context/` - privacy-safe people presence, posture state, scene movement, relative light, and relative sound | Direct Wi-Fi WebSocket; USB ADB recovery |
| Arduino UNO Q | `firmware/arduino-unoq/apps/seventh-sense-sensors/` - distance, room temperature, humidity, buttons, knob, pixels, buzzer, and breathing light pulse | HTTP telemetry and outbound command polling |
| Shared contracts | `shared/`, `schemas/`, and `docs/protocol/` | Versioned event and device protocols |
| Models and data | `models/`, `data/`, and backend training pipeline | Local CPU inference and auditable model registry |

## System architecture

```text
Galaxy Watch 7      RB3 Gen 2       Galaxy phone       Arduino UNO Q
body/activity       room/posture    digital context    workspace sensors
derived signals     derived scalars consent surface    ambient response
        \                |                |                 /
         +---------------+----------------+----------------+
                                 |
                       local Wi-Fi / USB transport
                                 |
                    Snapdragon X Elite Windows laptop
             normalize -> score -> fuse -> explain -> recommend
                                 |
                    http://127.0.0.1:4177 dashboard
                                 |
                   user-approved coordinated support
                       phone + Watch + Arduino LEDs
```

Each device reduces its input locally. RB3 discards camera frames after deriving bounded scalar features; audio content is never retained. The laptop combines only fresh signals, lowers confidence when modalities are absent or low quality, and reports each support target independently.

See [architecture](docs/architecture.md), [device integration](docs/device-integration.md), and [privacy and limitations](docs/privacy-and-limitations.md) for the full contracts.

## Primary dashboard

The main user experience is `apps/seventh-sense-experience`, served locally on port `4177`.

- **NOW** shows the current fused state, confidence, contributing evidence, device freshness, and a consent-aware support action.
- **EVENTS** preserves what happened, why the state changed, which signals contributed, what action was offered, and the observed outcome.
- **INSIGHTS** summarizes longer-running patterns without claiming medical certainty.
- Device cards expose Watch signals, RB3 context, Arduino distance/temperature/humidity, and phone availability.
- **Breathe with Nori** coordinates Watch guidance and the Arduino breathing LED pulse through the local backend.

Until verified live data arrives, the UI labels its deterministic fallback state as **Simulated**. It never presents fallback data as live hardware evidence.

## Connect physical devices

Run `setup.ps1` first, then put the laptop and devices on the same non-isolated Wi-Fi network. The script writes the exact current URLs to `artifacts/setup/device-endpoints.txt`.

| Device | Final activation step |
| --- | --- |
| Phone | Install `android/app/build/outputs/apk/debug/app-debug.apk`, select Wi-Fi, and enter the generated phone endpoint. Android requires one-time consent for protected permissions. |
| Watch | Install `android/watch-app/build/outputs/apk/debug/watch-app-debug.apk`, enter the generated Watch endpoint, and select **Reconnect**. |
| RB3 Gen 2 | Deploy `apps/rb3-vision-context/device/` over USB ADB once, then enable `seventh-sense-rb3.service`; subsequent telemetry is direct Wi-Fi. |
| Arduino UNO Q | Import `artifacts/setup/seventh-sense-sensors-demo-ready-over-wifi.zip` in Arduino App Lab and press **Run**. |

Wi-Fi credentials, Android permissions, and App Lab's Run action intentionally remain user-approved physical steps. The bootstrap does not silently change device security settings.

Detailed guides:

- [Android setup and troubleshooting](docs/android-troubleshooting.md)
- [Watch real-device validation](docs/watch-real-device-validation.md)
- [RB3 real-device validation](docs/rb3-real-device-validation.md)
- [Arduino demo-ready package](firmware/arduino-unoq/apps/seventh-sense-sensors/README.md)
- [Demo-day runbook](runbook/demo-day-runbook.md)

## Development and validation

The one-file path is preferred. Individual modules can still be run directly:

```powershell
# Backend
cd apps\windows-control-surface\backend
.venv\Scripts\python.exe -m app.cli serve --host 0.0.0.0 --port 8420

# New dashboard
cd apps\seventh-sense-experience
npm run dev:local -- --host 0.0.0.0
```

Run the final cross-module validation from the repository root:

```powershell
.\setup.ps1 -RunTests -NoStart
```

The checked paths include backend tests, RB3 Wi-Fi-service tests, and the new dashboard's tests, typecheck, and lint. The broader module-specific suites remain available through Gradle, pytest, and npm in their respective directories.

## Privacy and truth boundaries

- Runtime processing and orchestration are local; no cloud call is required for the live experience.
- Raw RB3 frames and audio content are not stored or sent to the laptop.
- Wrist temperature is a skin-temperature trend, not core body temperature.
- Arduino temperature and humidity describe the room, not the user.
- Cognitive load, focus stability, fatigue risk, and intervention urgency are probabilistic research/wellness estimates.
- Synthetic and simulated data are labeled; missing hardware is never represented as connected.
- Local data can be deleted with the backend `delete-local-data --confirm` command.

Read [PRIVACY.md](PRIVACY.md) and [privacy and limitations](docs/privacy-and-limitations.md) before collecting real participant data.

## Repository map

```text
apps/          dashboards, backend, Watch ingestion, and RB3 context
android/       phone and Galaxy Watch applications
firmware/      Arduino UNO Q App Lab packages
models/        scoring models, artifacts, and reports
data/          synthetic sample plus gitignored real-data locations
shared/        cross-device schemas and protocol fixtures
scripts/       module-specific setup, checks, demos, tests, and packaging
docs/          architecture, protocols, privacy, validation, and runbooks
presentation/  demo narrative and judge material
```

## Team

- Shama Zabeen Shaik - Team Lead (`shamazab@qti.qualcomm.com`)
- Dilshath Shaik (`dilshath@qti.qualcomm.com`)
- Manasa Bhupathiraju (`mbhupath@qti.qualcomm.com`)
- Gerard Louis Recinto (`grecinto@qti.qualcomm.com`)

## License

MIT - see [LICENSE](LICENSE).
