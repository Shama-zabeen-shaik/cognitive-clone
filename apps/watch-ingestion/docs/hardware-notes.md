# WRD6100 Hardware Notes

## Verified target

- Watch: WRD6100 SKU1 DVT1.1
- MCN: 10-82482-2015-REV:X7
- Debug board: 25-63742-P1 PWB Sub Debug Board QRD V5.0
- Debug FPC: 25-94160-P1 WRD100_DEBUG_FPC_V3.0 S0601 REVA
- ADB serial used for validation: recorded in the local raw probe, not committed here
- Product/device: `vienna for arm64` / `vienna64`
- Platform: Qualcomm/QTI `vienna`, arm64-v8a, 4 GB DDR
- OS: Android 16, API 36, userdebug/test-keys
- Bootloader: unlocked; verified boot state orange; verity enforcing

The inventory below was obtained from the physical device using Android
`getprop`, `pm list features`, `dumpsys sensorservice`, `dumpsys battery`, and
`dumpsys vibrator_manager`. Nothing is inferred from the model name alone.

## Verified capability table

| Capability | Real-device result | Evidence | Watch-app handling |
|---|---|---|---|
| accelerometer | Verified available | STMicro LSM6DSV, 1-239.98 Hz, wake/non-wake | Sampled on watch; derived movement only leaves device |
| gyroscope | Verified available | STMicro LSM6DSV, 1-239.98 Hz | Advertised; not required by first feature build |
| step activity | Verified available | QTI step detector and wrist pedometer | Permission declared; integration follows motion path |
| heart rate / PPG | Verified unavailable in SensorManager | No heart-rate or PPG endpoint among physical sensors | Always reported unavailable; no fabricated BPM |
| skin temperature | Verified available | Sensylink CT7117X, `qti.sensor.skin_temp` | Relative trend/baseline derived on watch |
| ambient temperature | Verified available | Sensylink CT7117X Android type 13 | Not used as skin temperature |
| ambient light | Verified available | TI OPT3001 | Available for later context fusion |
| pressure | Verified available | Bosch BMP5 | Available for later elevation/context features |
| magnetic field | Verified available | AKM AK0991x | Available for later orientation features |
| wrist tilt | Verified available | QTI wrist tilt gesture | Available for later gesture/context features |
| stationary/motion detect | Verified available | QTI stationary and motion detectors | Available for low-power wake decisions |
| Electro Neuro Graph | Endpoint present, semantics unverified | STMicro STENG1AX `qti.sensor.eng` | Excluded until vendor semantics and units are verified |
| wear detection | Verified unavailable as a dedicated endpoint | No verified wear-state sensor | Sent as null; no temperature-based guess |
| battery | Verified available | Android Battery Service | Normalized level and charging state |
| haptic actuator | Verified available | Amplitude control; click/double/tick/thud/pop/heavy-click | Real command timelines rendered on physical watch |
| display prompts | Verified available | Android watch display/UI | Dedicated watch UI module |
| background sampling | Implemented, device validation pending | Android health foreground service | Persistent notification and bounded offline queue |
| Bluetooth LE | Verified available | Android hardware feature | Candidate for later phone relay |
| direct Wi-Fi | Verified available | Android Wi-Fi feature | Candidate production transport; ADB reverse first |

## Privacy boundary

Raw acceleration and temperature samples are retained only in bounded memory
inside the watch process. The laptop receives derived motion intensity,
variability, stillness duration, relative skin-temperature trend, confidence,
coverage, battery state, and intervention state. The app makes no diagnosis or
medical claim.

## Development transport

Initial real-device validation uses ADB reverse:

```powershell
adb -s <watch-serial> reverse tcp:8420 tcp:8420
```

The watch then connects to
`ws://127.0.0.1:8420/api/v1/devices/watch/ws` using transport mode
`direct_backend`. The backend consequently labels the source as `live`, not
`simulated`.

For untethered operation, the persistent primary endpoint is set to the
laptop's LAN address. The watch rotates between Wi-Fi and localhost endpoints,
so loss of the debug-board connection does not stop sensing; events remain in
the bounded local queue until a reachable transport is restored.
