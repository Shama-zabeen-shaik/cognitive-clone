# Seventh Sense Wear OS App

Dedicated real-device application for Wear OS watches. It supports processed
BPM through Wear OS Health Services on commercial devices such as Galaxy
Watch7 and retains the raw-PPG estimator for Aspen development hardware.

## Data path

1. Physical sensors are sampled in `WatchSensingService`.
2. `WatchFeatureAccumulator` derives bounded motion and relative temperature features.
3. Only derived features enter `WatchSocketClient` and its persistent offline queue.
4. The laptop backend receives frames at `/api/v1/devices/watch/ws`.
5. Dashboard recovery commands are rendered using the physical vibrator HAL.

Commercial Wear OS devices use their platform heart-rate processing through
`HealthServicesHeartRateSource`; this is the preferred source. The Aspen
hardware contains a PPG sensor rather than a dedicated heart-rate sensor, so
the app also retains an on-watch PPG-to-BPM POC with signal-quality and motion
gating. `PpgSensorAdapter` discovers conservative raw-PPG SensorManager names.

Absolute BPM is displayed locally for validation. Only HR trend, deviation
from a mature personal baseline, quality, coverage, algorithm version, and
status can leave the watch. The estimator is not a medical device and is not
production-approved. See [`../../docs/watch-ppg-heart-rate-poc.md`](../../docs/watch-ppg-heart-rate-poc.md).

## Galaxy Watch skin temperature

Galaxy Watch5 and newer devices use `SamsungSkinTemperatureSource`, backed by
Samsung Health Sensor SDK 1.4.1 and the processed
`SKIN_TEMPERATURE_CONTINUOUS` tracker. The local SDK AAR is expected at
`libs/samsung-health-sensor-api-1.4.1.aar`. Download it from Samsung Developer
with an authorized account; the authenticated vendor binary is intentionally
ignored by Git. When it is present, Gradle adds the optional `src/samsungSdk`
implementation automatically. Clean clones without the AAR use an unavailable
fallback and continue to compile. Testing requires Health Platform 1.6.5 or
newer and Health Platform developer mode; Samsung partner approval is required
before public distribution.

The watch shows the latest wrist skin temperature locally. Only relative trend,
quality, and baseline deviation enter the backend feature stream. Wrist skin
temperature is not body/core temperature and is used for wellness research,
not medical diagnosis or treatment.

## Transport endpoints

The app accepts a persistent primary endpoint through the launch intent extra
`watch_endpoint`. It rotates between that endpoint and the local ADB endpoint
when a connection fails. This permits installation/configuration on the debug
board followed by normal untethered Wi-Fi use.

```powershell
adb -s <serial> shell am start -n com.cognitiveclone.watch/.MainActivity `
  --es watch_endpoint ws://<laptop-ip>:8420/api/v1/devices/watch/ws
```

Production transport and pairing must use TLS and a provisioned per-device
secret.
