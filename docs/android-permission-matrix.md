# Android Permission Matrix

Every capability the phone module can use, how it's declared, how the app
checks it at runtime (`core/permissions/.../AndroidCapabilitySource.kt`),
what happens when it's missing, and whether `scripts/setup_android.*` can
grant it automatically. See
[`android-module-architecture.md`](android-module-architecture.md) for how
`CapabilityManager` feeds these states into onboarding and the Settings
screen, and [`privacy-and-limitations.md`](privacy-and-limitations.md) for
the project-wide privacy stance.

No capability is required to use the app. Denying any of the below simply
holds that one signal's `CapabilityState` at `permission_denied` /
`disabled` — the rest of the sensing pipeline, connection to the laptop,
check-ins, and interventions all continue to work.

| Capability (`CapabilityNames`) | Manifest permission | Kind | Runtime check | ADB-grantable? | Denied behavior |
|---|---|---|---|---|---|
| `activity_recognition` | `android.permission.ACTIVITY_RECOGNITION` | Normal runtime permission (API 29+ only; no-op below that) | `ContextCompat.checkSelfPermission` | **Yes** — `pm grant` | Module 2 (activity/mobility) reports `permission_denied`; no mobility signal is sent |
| `notification_access` | *(none — special access, not a manifest permission)* | Special access, toggled in Settings | `NotificationManagerCompat.getEnabledListenerPackages` contains our package | **No** | Module 5 (notification load) reports `permission_denied`; no notification-pressure signal is sent |
| `usage_access` | `android.permission.PACKAGE_USAGE_STATS` (declared with `tools:ignore="ProtectedPermissions"`) | Special access (AppOpsManager), not a runtime-dialog permission | `AppOpsManager.unsafeCheckOpNoThrow(OPSTR_GET_USAGE_STATS, ...) == MODE_ALLOWED` | **No** | Module 4 (app usage) reports `permission_denied`; no app-usage-category signal is sent |
| `location` | `android.permission.ACCESS_FINE_LOCATION` + `ACCESS_COARSE_LOCATION` | Normal runtime permission | `ContextCompat.checkSelfPermission` (either fine or coarse) | **Yes** — `pm grant` | Module 6 (semantic location) reports `permission_denied`; location is entirely optional and off by default even when granted (see `SignalSettingsStore`) |
| `battery_optimization_exempt` | *(none — system dialog, not a manifest permission)* | Special access | `PowerManager.isIgnoringBatteryOptimizations` | **No** (the `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` intent still requires a human tap on the system dialog) | Sensing continues, but the OS may defer/kill the foreground service more aggressively under Doze; connection drops are more likely |

Two permissions are declared but not user-facing "capabilities" in this
matrix because they're always-on and never denied by a user prompt:
`POST_NOTIFICATIONS` (Android 13+ requires this for the foreground
service's persistent notification — the app requests it during onboarding
like a normal runtime permission, but there's no corresponding sensing
signal to degrade) and `INTERNET`/`ACCESS_NETWORK_STATE`/
`FOREGROUND_SERVICE`/`FOREGROUND_SERVICE_DATA_SYNC` (install-time, never
prompted).

## Why two permissions are ADB-grantable and three aren't

`ACTIVITY_RECOGNITION` and `ACCESS_FINE_LOCATION`/`ACCESS_COARSE_LOCATION`
are ordinary "dangerous" runtime permissions — the same class as camera or
contacts — so `adb shell pm grant <pkg> <permission>` is a fully legitimate,
Android-documented mechanism and `setup_android.ps1`/`.sh` uses it directly.

`NOTIFICATION_ACCESS`, `PACKAGE_USAGE_STATS`, and battery-optimization
exemption are **special app access**, Android's separate category for
permissions considered sensitive enough to require a deliberate trip
through Settings — there is no `pm grant`-equivalent for them by design, on
any stock Android build. The setup script opens the correct Settings screen
(`ACTION_NOTIFICATION_LISTENER_SETTINGS`, `ACTION_USAGE_ACCESS_SETTINGS`,
`ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`) and then re-checks the real
capability state — it never reports these as granted without independently
verifying them, and it never simulates the tap for you.

## Verifying capability state manually

Everything the app itself checks can be inspected directly:

```bash
# Activity recognition / location (dumpsys package shows each permission's granted state)
adb shell dumpsys package com.cognitiveclone.phone | grep -A1 "ACTIVITY_RECOGNITION\|ACCESS_FINE_LOCATION"

# Notification listener access
adb shell settings get secure enabled_notification_listeners
# -> should contain com.cognitiveclone.phone/com.cognitiveclone.phone.core.sensing.environment.notifications.CognitiveCloneNotificationListenerService

# Usage access
adb shell appops get com.cognitiveclone.phone android:get_usage_stats
# -> "get_usage_stats: allow" when granted

# Battery optimization exemption
adb shell dumpsys deviceidle whitelist | grep com.cognitiveclone.phone
```

These are exactly the commands `scripts/setup_android.ps1`/`.sh` run to
build its readiness report.
