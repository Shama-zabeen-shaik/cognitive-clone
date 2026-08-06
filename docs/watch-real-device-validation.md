# Watch Real-Device Validation

## Current status

The physical WRD6100 SKU1 DVT1.1 is running the dedicated Seventh Sense watch
application. It streams derived features directly to the Snapdragon laptop over
Wi-Fi with no ADB reverse tunnel. Its Android sensor, battery, network,
vibrator, and service inventory has been captured. Simulated results remain
clearly separated from this physical-device evidence.

## Physical device evidence

| Item | Verified result |
|---|---|
| Device | Qualcomm `vienna64`, Android 16/API 36 userdebug |
| ADB | Authorized physical target |
| Motion | LSM6DSV accelerometer and gyroscope |
| Activity | QTI step detector, wrist pedometer, motion/stationary detection |
| Temperature | CT7117X ambient and skin-temperature endpoints |
| Context | OPT3001 light, BMP5 pressure, AK0991x magnetic field |
| Haptics | Real vibrator HAL with amplitude control and six effects |
| Heart rate | No standard heart-rate/PPG endpoint exposed in this firmware |
| Networking | BLE and Wi-Fi advertised by Android |
| Untethered data | Direct Wi-Fi to laptop `192.168.1.81:8420`; no ADB device or reverse tunnel |

## Real watch application

`android/watch-app` implements:

- Verified sensor discovery and sampling
- On-watch rolling activity and skin-temperature feature extraction
- No raw physiology or motion transmission
- Persistent bounded event queue and reconnect backoff
- Exact watch registration, feature, heartbeat, command and acknowledgment frames
- Physical recovery haptics with ACCEPTED, STARTED and COMPLETED acknowledgments
- Foreground health service for continuous sensing
- Compact Seventh Sense watch UI with connection, activity, baseline and privacy state
- Explicit `unavailable` heart-rate and null wear state

## Validation matrix

| Test | State | Acceptance criterion |
|---|---|---|
| Hardware inventory | Passed | Physical sensor/HAL names captured |
| Watch feature unit tests | Passed | Included in successful `:watch-app:testDebugUnitTest` build |
| APK compile | Passed | `:watch-app:assembleDebug` succeeded in 1m 28s |
| APK install | Passed | Streamed ADB install returned `Success` |
| Registration | Passed | Physical WRD6100 connected with `direct_backend`, `source_mode=live` |
| Server clock synchronization | Passed | Current UTC feature and heartbeat timestamps received after rebuild |
| Real feature flow | Passed | Physical sequence advanced continuously with current timestamps |
| Direct Wi-Fi transport | Passed | Sequence advanced with USB ADB absent and no reverse tunnel |
| Foreground continuity | Passed (short validation) | Service remained live after USB data removal/display sleep |
| Raw-data boundary | Implemented; runtime audit pending | Frames contain derived values only |
| Controlled reconnect | Passed | Server-initiated close recovered automatically over Wi-Fi; sequence advanced 302 to 305 |
| Long-outage queue replay | Pending | Requires an intentional multi-minute backend outage and replay audit |
| Physical haptic | Passed | User felt Wi-Fi command; backend reached `COMPLETED` |
| Event-to-dashboard P95 | Pending | Under 1 second |
| Command-to-haptic P95 | Pending | One quiet-check-in completion observed in 402 ms; P95 requires repeated trials |
| Heart rate | Correctly unavailable | No fabricated HR values emitted |

## Build and deployment

```powershell
cd C:\Users\qc_de\Downloads\cognitive-clone\android
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio1\jbr'
.\gradlew.bat :watch-app:testDebugUnitTest :watch-app:assembleDebug --no-daemon

$adb = 'C:\Users\qc_de\AppData\Local\Android\Sdk\platform-tools\adb.exe'
& $adb -s <watch-serial> install -r '.\watch-app\build\outputs\apk\debug\watch-app-debug.apk'
& $adb -s <watch-serial> shell am start `
  -n com.cognitiveclone.watch/.MainActivity `
  --es watch_endpoint 'ws://<laptop-lan-ip>:8420/api/v1/devices/watch/ws'
```

Measured results must be recorded exactly; missed targets are not hidden.
