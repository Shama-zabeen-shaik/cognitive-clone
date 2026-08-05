# Android Real-Device Validation

This project was built entirely without a physical Android phone connected
(explicit constraint for this work). This document is the honest boundary
between what was actually verified and what remains deferred until a real
device (a Samsung Galaxy S25 Ultra, per
[`device-integration.md`](device-integration.md) §2) is available. Nothing
in Category B has been run; nothing in Category B is claimed as working —
only as *implemented*, and expected to work based on Category A evidence.

All counts below were re-verified fresh while writing this document (not
carried over from an earlier claim) — see the exact commands under each
item.

## Category A — verified without hardware (done)

### Build and static checks

- **Full Gradle build** across all ~14 modules: `./gradlew.bat build`
  succeeds (`BUILD SUCCESSFUL`).
- **App module lint**: `./gradlew.bat :app:lintDebug` -> 0 errors, 26
  warnings (all pre-existing dependency-version/deprecation notices, none
  introduced by this project's own code — see
  `android/app/build/reports/lint-results-debug.txt`).
- **Manifest merge**: `:app:processDebugMainManifest` succeeds, including
  the dev-only `cognitiveclone://dev/start-sensing` intent filter.

### Unit tests

- **203 distinct debug-variant JUnit tests pass** across the Android
  project, counted fresh by summing the `tests=` attribute of every
  `**/build/test-results/*/TEST-*.xml` under `testDebugUnitTest` (excluding
  the duplicate `testReleaseUnitTest` variant reports) — not carried over
  from any earlier session's count. Command used:
  ```bash
  find . -path "*/build/test-results/*/TEST-*.xml" ! -path "*/build/test-results/testRelease*" \
    | xargs grep -o 'tests="[0-9]*"' # summed per file
  ```
- Coverage includes: protocol frame encode/decode, offline queue
  enqueue/retry/dead-letter logic, reconnect backoff jitter bounds,
  cognitive feature aggregation math, capability-state checks against
  Robolectric-shadowed `PackageManager`/`AppOpsManager`/
  `NotificationManagerCompat`/`PowerManager` (real API call sites, shadowed
  OS state — not stubbed application logic), ViewModel state machines for
  every `feature-*` screen, Room DAO behavior (in-memory database),
  `DeviceWebSocketClient` against a real embedded OkHttp `MockWebServer`
  (a real WebSocket handshake and frame exchange, just not over a real
  network to a real phone).
- **44/44 backend tests pass**
  (`apps/windows-control-surface/backend/.venv/Scripts/python.exe -m pytest -q`),
  including the phone device-channel tests (registration, dedup, sequence
  tracking, force-disconnect).

### End-to-end protocol validation (simulator, not mocks)

`scripts/simulate_phone_client.py` speaks the *real* wire protocol
(`docs/protocol/android-device-protocol.md`) against the *real* running
backend — not a mocked server. Verified live during this project:

- Registration handshake, session token issuance.
- Event ingestion through the same `LiveStateService.ingest_events()` path
  the ML platform's own simulator drives.
- Duplicate `eventId` rejection (`event_ack.status = "duplicate"`).
- Command dispatch -> `command_ack` round trip, including status
  transitions surfaced on `GET /api/v1/devices/phone/commands/{id}`.
- Offline-queue replay after a forced server-side disconnect
  (`POST /api/v1/devices/phone/disconnect`).
- Dashboard live observability: watched `WS /api/v1/live` directly during
  a simulator run and confirmed `device.state` and `device.command_ack`
  topics fire with the exact shape the frontend types expect.
- `GET /api/v1/devices/phone/state` response shape checked against the
  TypeScript `PhoneDeviceState` type via `curl` + manual comparison.

### Frontend

- `npx tsc -b --noEmit`, `npx eslint . --ext .ts,.tsx`, and `npm run build`
  all pass for the dashboard including the new Phone Device page.
- **Not interactively tested in a browser this session** — the user
  declined browser tooling for this session. UI correctness was verified
  by code review plus the live WS/REST checks above (confirms the data
  layer is correct; does not confirm pixel-level rendering, layout at
  different window sizes, or interactive click-through).

## Category B — deferred until a physical device is connected

None of the following have been exercised. They require a real Android
phone (or at minimum a real emulator with Google Play services, for the
location/notification/usage-access APIs to behave realistically).

- **Running `scripts/setup_android.ps1`/`.sh` against a real device.** The
  scripts have been syntax-validated (`PSParser::Tokenize`, `bash -n`) and
  built from real, individually-correct `adb`/`pm`/`am`/`dumpsys` commands,
  but the end-to-end script has never executed against live `adb` output.
- **Real permission grant flow and Settings deep links**, especially on
  Samsung One UI (the target device is a Galaxy S25 Ultra) — AOSP intent
  actions like `ACTION_USAGE_ACCESS_SETTINGS` are not guaranteed to land on
  the expected screen on every OEM skin (see
  [`android-troubleshooting.md`](android-troubleshooting.md)).
- **Real sensor callbacks**: Activity Recognition Transition API actually
  firing on real motion, `NotificationListenerService` actually receiving
  real notification postings, `UsageStatsManager` actually accumulating
  real foreground-app time, semantic location reverse-geocoding a real GPS
  fix, real screen on/off broadcast timing.
- **Foreground service survival under real Doze/App Standby/battery
  optimization**, and real behavior of the battery-optimization-exemption
  system dialog.
- **Real network conditions**: USB `adb reverse` vs. Wi-Fi mode switching,
  real Wi-Fi drop/reconnect (only the server-forced-disconnect path was
  exercised, via software, not an actual radio/network interruption),
  behavior on a real LAN with a real firewall.
- **Visual/UX verification on an actual screen**: Compose layout at the
  device's real resolution/density, dark/light theme switching, TalkBack/
  accessibility behavior, real touch interaction with breathing/check-in
  screens.
- **Performance and battery impact** of the foreground sensing service
  over a real multi-hour session; APK install size and cold-start time on
  real hardware.
- **Multi-day queue/session stability** — the offline queue's `MAX_QUEUE_SIZE`
  and dead-letter eviction logic is unit-tested, not exercised under a
  real multi-hour-offline scenario.

## How to close the Category B gap

1. Connect a phone with USB debugging enabled.
2. `./scripts/setup_android.ps1` (or `.sh`) from the repo root.
3. Work through any "Manual action required" lines in its readiness report.
4. Follow [`demo-phone-flow.md`](demo-phone-flow.md) Path B.
5. Update this document's Category B section item-by-item as each is
   actually observed working — do not mark an item done from inference;
   only from an observed result on the device.
