# Android Module Troubleshooting

Problems encountered (and their real root causes and fixes) while building
and testing the phone module without a physical device, plus the checks to
run once a device is attached. See
[`android-real-device-validation.md`](android-real-device-validation.md) for
what's been verified vs. still deferred to real hardware.

## Build

### "Unclosed comment" in a `.kt` file that clearly has a closing `*/`

Kotlin block comments (`/* ... */`) nest, unlike C/Java. A KDoc comment
that contains a literal `/*` anywhere in its text — e.g. documenting a path
like `schemas/android/*.schema.json` inside a comment — opens what Kotlin
treats as a second, inner comment, and the real closing `*/` only closes
that inner one. Fix: rephrase the comment so it contains no literal `/*`
sequence (spell out "star" or restructure the sentence).

### `org.xml.sax.SAXParseException: The string "--" is not permitted within comments`

The same nesting trap, but in XML: an `<!-- ... -->` comment containing a
literal `--` (e.g. "not general-purpose --\u200bit only ever...") fails
manifest merging with a parse error pointing at the offending line/column.
Fix: remove the double-dash from the comment text.

### `:module:kspXxxKotlin` fails with "X could not be resolved" for a class that obviously exists

Stale incremental KSP (Hilt annotation processing) cache, most often after
adding a new class that another module's Hilt graph depends on. Fix:

```powershell
.\gradlew.bat :<module>:clean
```

then rebuild. Don't spend time chasing a "real" dependency problem before
trying this — it's the far more common cause in this project.

### `FileSystemException` on a `bundleLibCompileToJarRelease`-type task (file in use)

A stale Gradle daemon is holding a file lock from a previous run. Fix:

```powershell
.\gradlew.bat --stop
```

then retry. A cold rebuild after this can take 10+ minutes; run it as a
background command rather than blocking on it.

### Wrong Retrofit kotlinx.serialization converter import

`retrofit2.converter.kotlinx.serialization.asConverterFactory` does not
exist. The real artifact is
`com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory`
— check the actual jar contents if an import you'd expect from Retrofit's
own package isn't resolving.

### `JAVA_HOME is not set and no 'java' command could be found`

`gradlew`/`gradlew.bat` needs a JDK. If Android Studio is installed, its
bundled JBR works without a separate JDK install:

```bash
export JAVA_HOME="C:/Program Files/Android/Android Studio/jbr"
# or, depending on install: "C:/Program Files/Android/Android Studio1/jbr"
```

## Tests

### `DeviceWebSocketClientTest` (or similar OkHttp-backed test) is flaky

`kotlinx-coroutines-test`'s `runTest` uses a virtual-time scheduler that
does not observe channel resumptions triggered from a real external thread
(OkHttp's own dispatcher thread, in this case) — so a test can hang or race
depending on scheduling, not because the production code is wrong. Fix: use
`runBlocking` for tests that drive a real OkHttp client/server pair, and
explicitly shut down `OkHttpClient.dispatcher.executorService` and
`connectionPool`, plus close the server-side socket explicitly, before the
test method returns. Verify stability by repeating the run several times,
not just once.

### A test function using `= runBlocking { ... }` fails with "should be void"

JUnit4 requires `@Test` methods to return `Unit`. An expression-body test
(`fun x() = runBlocking { ... }`) infers its return type from the block's
last statement — if that statement happens to return something (e.g.
`socket?.close()` returning `Boolean?`), the whole test method's inferred
type is no longer `Unit`. Fix: add an explicit `Unit` (or reorder so the
last statement is naturally `Unit`-typed) as the final line of the block.

### Robolectric `AndroidCapabilitySourceTest` (or similar) doesn't exercise the branch you expect

Two independent gotchas stack here:

1. Robolectric's default SDK (when `@Config` doesn't pin one) can be below
   the API level a check branches on — e.g. `ACTIVITY_RECOGNITION` is a
   no-op permission below API 29, so a test run against a lower default SDK
   silently exercises the wrong branch. Pin it explicitly:
   `@Config(sdk = [33])`.
2. Robolectric's `AppOpsManager` shadow defaults every op to
   `MODE_ALLOWED`, which will make a "permission denied" test pass for the
   wrong reason. Set it explicitly:
   `shadowOf(appOps).setMode(AppOpsManager.OPSTR_GET_USAGE_STATS, uid, pkg, AppOpsManager.MODE_ERRORED)`.

## Gradle module wiring

### `Unresolved reference` for a type from another module, but the dependency line is right there

Check whether the dependency should be `api(...)` instead of
`implementation(...)`. If module `B`'s own public function signature
returns or accepts a type from module `A`, `A` must be exposed via `api()`
in `B`'s `build.gradle.kts` — `implementation()` hides it from anything
that depends on `B` in turn. This bit `data` and `domain` more than once
during this project.

## ADB / device setup (`scripts/setup_android.*`)

### `adb devices` shows nothing

USB debugging is off, or the cable is charge-only. Enable Developer
Options (tap Build Number 7 times in Settings > About Phone), then
Settings > Developer Options > USB debugging. `setup_android.ps1`/`.sh`
treat "no device" as a normal, non-error exit — re-run once connected.

### Device shows as `unauthorized`

Accept the "Allow USB debugging?" prompt on the phone itself (it only
appears once per host machine's RSA key, and only if the phone screen is
unlocked when ADB tries to connect).

### `pm grant` reports success but the permission check still fails

`pm grant` silently no-ops on a permission that isn't declared as
requestable at the current API level, or that's already an install-time
permission (nothing to grant). This is why `setup_android.*` always
re-checks the real state via `dumpsys package` afterward instead of
trusting the grant command's own exit code — see
[`android-permission-matrix.md`](android-permission-matrix.md).

### Notification listener / usage access Settings deep link opens the wrong screen

`ACTION_NOTIFICATION_LISTENER_SETTINGS` and
`ACTION_USAGE_ACCESS_SETTINGS` are AOSP intents; some OEM skins (especially
heavily customized ones) redirect them to a generic list instead of
scrolling straight to this app. This is a best-effort deep link, not a
guarantee — the script's readiness report always re-verifies the actual
state rather than assuming the deep link landed correctly.

### `adb reverse` succeeds but the app still can't connect

`adb reverse` only forwards the *phone's* loopback (`127.0.0.1:8420` as
seen from the phone) to the host's `127.0.0.1:8420` — it does nothing if
the backend isn't actually listening on that port on the host, or if a
previous `adb reverse` for a different port is stale. Check both:

```bash
adb reverse --list
curl http://127.0.0.1:8420/api/v1/devices/phone/state
```

### App connects over USB but not over Wi-Fi

Wi-Fi mode requires the phone to reach the laptop's LAN IP directly (no
`adb reverse` involved) — see `ConnectionScreen`'s manual host/port entry
and [`android-device-protocol.md`](protocol/android-device-protocol.md).
Confirm both devices are on the same network/subnet and that Windows
Firewall allows inbound connections to the backend's port.
