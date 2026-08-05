# Android Module Architecture

The phone companion (`android/`, package `com.cognitiveclone.phone`) is a
multi-module Gradle/Kotlin project built on Jetpack Compose + Hilt. This
document maps the module graph and the runtime data flow. For the wire
protocol to the laptop, see
[`protocol/android-device-protocol.md`](protocol/android-device-protocol.md).
For what's been verified without a physical phone vs. what's deferred, see
[`android-real-device-validation.md`](android-real-device-validation.md).

## Module graph

```
app  ─────────────────────────────────────────────────────────────┐
 │  (SensingCoordinator, SensingForegroundService, NavHost, DI)    │
 ▼                                                                 │
feature-onboarding, feature-connection, feature-checkin,          │
feature-context, feature-intervention, feature-diagnostics,       │
feature-settings                                                  │
 │  (Compose screens + ViewModels, one module per user-facing area)│
 ▼                                                                 │
domain            (RegisterDevice, SendEvent, SubmitCheckIn,      │
                    HandleCommand, CompleteIntervention)          │
 ▼                                                                 │
data              (ConnectionRepository, EventQueueRepository,    │
                    CheckInRepository, SequenceNumberProvider)    │
 ▼                                                                 │
core:network        core:database       core:permissions          │
core:sensing-behavior   core:sensing-environment   core:features   │
 ▼                                                                 │
core:model  (pure Kotlin/JVM — protocol frames + domain models)   │
core:common (pure Kotlin/JVM — AppResult, DispatcherProvider,     │
             RedactedLogger, ReconnectBackoff)                    │
```

Dependency direction is strictly downward (`app` → `feature-*` → `domain` →
`data` → `core:*`); no `core:*` module depends on `feature-*`, `domain`, or
`data`. `core:model` and `core:common` are pure-JVM (no Android
dependency), so their logic is testable with plain JUnit, no Robolectric.

## `core:model` — protocol and domain types

Pure Kotlin. Two families of types:

- **Wire frames** (`RegisterFrame`, `EventFrame`, `CommandFrame`,
  `CommandAckFrame`, `HeartbeatFrame`, and the `InboundFrame` sealed
  hierarchy decoded via `decodeInboundFrame()`) — kotlinx.serialization
  models matching the JSON schemas in `schemas/android/`.
- **Domain models** — `ActivitySnapshot`/`MobilitySummary`,
  `ScreenInteractionSummary`, `AppUsageSummary`, `NotificationLoadSummary`,
  `SemanticLocationSnapshot`, `DeviceContextSnapshot`,
  `FeatureWindowScores`/`FeatureWindow`, `CheckInInput`/`FocusLevel`/
  `EnergyLevel`/`OverloadLevel`, `CapabilityState`/`CapabilityNames`,
  `ConnectionState`/`SessionInfo`/`ConnectionStatus`/`ConnectionMode`,
  `DeviceIdentity`.

## `core:common` — cross-cutting utilities

`AppResult`/`AppError` (typed result type used instead of exceptions across
module boundaries), `DispatcherProvider` (injectable coroutine dispatchers
for testability), `RedactedLogger` (strips anything that isn't already a
derived/aggregate value before logging), `ReconnectBackoff`
(`nextDelayMs(attempt, baseDelayMs=1000L, maxDelayMs=60000L, random)` —
exponential backoff with full jitter, used by `ConnectionRepository`'s
reconnect loop).

## `core:database` — local persistence (Room)

`CognitiveCloneDatabase` (Room, currently schema version 2,
`fallbackToDestructiveMigration`). Three areas:

- `QueuedEventDao` — the offline event queue (Module 11): `enqueue()`,
  `markFailedIncrementRetry()` (caps at `MAX_RETRY_COUNT = 8`, then the
  event is marked dead-lettered rather than retried forever), a
  `MAX_QUEUE_SIZE = 5000` bound with oldest-first eviction.
- `CheckInRecordEntity`/`CheckInRecordDao` — submitted check-ins, kept
  locally for the Diagnostics screen's export.
- `InterventionRecordEntity`/`InterventionRecordDao` — intervention
  history, with `observeAll(): Flow<List<...>>` for the live UI and
  `clearAll()` for the "clear local data" diagnostics action.

## `core:network` — transport primitives

`DeviceWebSocketClient` (OkHttp WebSocket wrapper exposing a
`SocketEvent` sealed interface — `Opened`/`MessageReceived`/`Closed`/
`Failure` — so callers never touch the OkHttp `WebSocketListener` API
directly), `ConnectionProfile`/`ConnectionProfileStore` (DataStore-backed;
default host/port is `127.0.0.1:8420`, path
`/api/v1/devices/phone/ws`), `SecureTokenStore` (Android Keystore-backed
EncryptedSharedPreferences for the session token), `PairingTokenClient`
(fetches the one-time pairing token from
`GET /api/v1/devices/pairing-token` during first-run pairing).

## `core:permissions` — capability abstraction

`CapabilitySource` is an interface with two implementations:
`AndroidCapabilitySource` (real `PackageManager`/`AppOpsManager`/
`NotificationManagerCompat`/`PowerManager` checks — see
[`android-permission-matrix.md`](android-permission-matrix.md) for exactly
what each check does) and `FakeCapabilitySource` (used by every other
module's tests, and available as a manual override for UI development
without touching real OS permission state). `CapabilityManager` is the
single source of truth the rest of the app queries for
`CapabilityState` per `CapabilityNames` constant.

## `core:sensing-behavior` and `core:sensing-environment` — signal sources

Six sensing modules, each with a `*Provider` interface, a `Real*Provider`
(actual Android API calls — Activity Recognition Transition API,
`UsageStatsManager`, screen on/off broadcasts, `NotificationListenerService`,
`FusedLocationProviderClient` reverse-geocoded to a semantic label only,
`ConnectivityManager`/`BatteryManager` for device context), and a
`Fake*Provider` (deterministic synthetic signal generator, used in tests
and demo mode):

| Module | Provider | Behavioral module # |
|---|---|---|
| `sensing-behavior` | `ActivityProvider` | 2 (activity/mobility) |
| `sensing-behavior` | `ScreenInteractionProvider` | 3 (screen/interaction rhythm) |
| `sensing-behavior` | `AppUsageProvider` | 4 (app usage, category-level only) |
| `sensing-environment` | `NotificationLoadProvider` | 5 (notification load — count/category, never content) |
| `sensing-environment` | `SemanticLocationProvider` | 6 (semantic location — "home"/"work"/"other", never raw coordinates off-device) |
| `sensing-environment` | `DeviceContextProvider` | 7 (charging state, connectivity type, do-not-disturb) |

## `core:features` — cognitive feature aggregation (Module 10)

Pure Kotlin, no Android dependency. `RollingWindow` (fixed-duration
rolling buffer over timestamped values) and `CognitiveFeatureAggregator`,
which folds the six providers' summaries into `FeatureWindowScores`
(focus/energy/overload-adjacent derived scores) — this is what
`SensingCoordinator` publishes as semantic events, never raw sensor
readings.

## `data` — repositories

`ConnectionRepository` is the largest class in the project: owns the
reconnect loop (uses `ReconnectBackoff`), the heartbeat+drain loop, and
`commands: SharedFlow<CommandFrame>` (inbound commands from the laptop).
`EventQueueRepository` wraps `QueuedEventDao` for the offline-safe send
path. `CheckInRepository` persists+sends check-ins. `SequenceNumberProvider`
issues the monotonic per-session sequence numbers the protocol uses for
gap detection (see
[`android-device-protocol.md`](protocol/android-device-protocol.md#reliability)).

## `domain` — use cases

Thin, single-purpose classes over the repositories: `RegisterDevice`,
`SendEvent`, `SubmitCheckIn`, `HandleCommand` (dispatches an inbound
`CommandFrame` to the right feature — nudge, breathing, check-in request,
cancel), `CompleteIntervention`.

## `feature-*` — Compose UI

One module per user-facing area, each a `*Screen` + `*ViewModel` pair (plus
a couple of area-specific helpers):

- `feature-onboarding` — `OnboardingScreen`, `PermissionsScreen`,
  `ConsentStore`, `CapabilityPresentation` (human-readable copy per
  `CapabilityState`).
- `feature-connection` — `ConnectionScreen`/`ConnectionViewModel` (pairing,
  connection status, manual host/port entry).
- `feature-checkin` — `CheckInScreen`/`CheckInViewModel`.
- `feature-context` — `LiveContextScreen` (shows the phone's own current
  derived signals — a local mirror of what's being sent).
- `feature-intervention` — `InterventionsListScreen`, `BreathingScreen`
  (`BreathingCycleState` state machine), `SimpleInterventionScreen`
  (focus/recovery mode), `InterventionStatusLabel`.
- `feature-diagnostics` — `DiagnosticsScreen` (connection/queue/capability
  status at a glance) and `DiagnosticsExport` (redacted export — aggregate
  values only, never raw signal content).
- `feature-settings` — `SettingsScreen`, `SignalSettingsStore` (per-signal
  on/off toggles, e.g. location is off by default even once granted),
  `PortValidation`.

## `app` — composition root

`CognitiveCloneNavHost` wires every `feature-*` screen into one nav graph.
`SensingCoordinator` is the glue object: subscribes all six providers into
`CognitiveFeatureAggregator`, publishes derived scores on a 60s cadence,
and collects `ConnectionRepository.commands` into `HandleCommand`.
`SensingForegroundService` hosts `SensingCoordinator` as an Android
foreground service (`foregroundServiceType="dataSync"`) so sensing survives
the app being backgrounded. `MainActivity` wires Start/Stop sensing to the
service and — dev-only — handles the `cognitiveclone://dev/start-sensing`
deep link that `scripts/setup_android.*` uses to start a session over ADB
without a manual tap (see the intent-filter comment in
`app/src/main/AndroidManifest.xml`).

## Data flow, end to end

```
Real*Provider (Android API callback)
  → *Summary domain model
  → CognitiveFeatureAggregator (core:features)
  → FeatureWindowScores
  → SensingCoordinator publishes an EventFrame
  → EventQueueRepository (Room-backed offline queue)
  → ConnectionRepository (WebSocket send, with reconnect/backoff/drain)
  → laptop backend (app/services/device_channel.py)
  → LiveStateService.ingest_events() (same pipeline the simulator drives)
  → dashboard (WS /api/v1/live broadcast + REST polling)
```

Commands flow the opposite direction: dashboard dev control → `POST
/api/v1/devices/phone/commands` → `PhoneDeviceChannel` → `CommandFrame` over
the WebSocket → `ConnectionRepository.commands` → `HandleCommand` → the
relevant `feature-intervention`/`feature-checkin` screen → `CommandAckFrame`
back to the laptop, mirrored on the dashboard's recent-commands table.
