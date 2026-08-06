# Seventh Sense WRD6100 App

Dedicated real-device application for the Qualcomm WRD6100 reference watch.
It is deliberately separate from the Samsung phone application.

## Data path

1. Physical sensors are sampled in `WatchSensingService`.
2. `WatchFeatureAccumulator` derives bounded motion and relative temperature features.
3. Only derived features enter `WatchSocketClient` and its persistent offline queue.
4. The laptop backend receives frames at `/api/v1/devices/watch/ws`.
5. Dashboard recovery commands are rendered using the physical vibrator HAL.

Heart rate is explicitly unavailable because the current firmware exposes no
standard heart-rate/PPG SensorManager endpoint.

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
