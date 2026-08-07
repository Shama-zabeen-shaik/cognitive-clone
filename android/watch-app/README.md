# Seventh Sense Watch 7

The Watch 7 is a direct Wi-Fi contributor to the shared Seventh Sense state. It sends only derived motion, processed heart-rate, wrist-temperature trend, quality, battery, and baseline metadata to the desktop backend. Raw sensor samples are not transmitted.

## Trust boundary

- Heart rate is processed BPM from the Samsung Health Sensor SDK on supported Samsung watches; this app does not claim a separately validated clinical algorithm.
- Temperature is wrist skin temperature, not core body temperature.
- A capability becomes `verified_available` only after the Samsung service connects and returns the corresponding tracker.
- The app is for wellness/cognitive-load support and is not a medical device.

## Build and connect

1. Open the repository's `android` directory in Android Studio.
2. Build/run the `watch-app` configuration on the paired Galaxy Watch 7. For a watch-only command-line build, use `gradlew :watch-app:assembleDebug -PwatchOnly`.
3. Grant activity, heart-rate, skin-temperature, and notification permissions.
4. Enter `ws://<desktop-lan-ip>:8420/api/v1/devices/watch/ws` and choose **Connect live**.

The foreground service reconnects with bounded exponential backoff, reports sensor provenance in the watch UI, emits features every 15 seconds, and acknowledges physical haptic interventions.
During direct-Wi-Fi development sessions it holds a scoped high-performance Wi-Fi lock only while that visible foreground service is active. A production release should additionally support the Wear OS phone data layer so the watch can fall back to its companion connection without forcing Wi-Fi to stay awake.
