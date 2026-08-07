# Watch Real-Device Validation

**WRD6100 SKU1 DVT1.1 — Debug board: 25-63742-P1 PWB Sub Debug Board QRD V5.0**

## Status

**No real WRD6100 hardware binding is implemented or claimed in
`apps/watch-ingestion`.**

Real WRD6100 access is not configured until verified tooling is available.
The WRD6100 adapter therefore remains simulated (`source_mode: simulated`).

A separate physical Galaxy Watch 7 application now exists in
`android/watch-app`. On the validated Watch 7 it has streamed processed heart
rate and wrist skin temperature through Samsung Health Sensor SDK and has
completed guided-breathing haptic command/ack tests. That evidence does not
change any WRD6100 claim, and a Watch 7 session is considered live only while
its feature timestamp is fresh.

## What is verified (mock path)

| Component | Verified | Method |
|-----------|----------|--------|
| WatchDeviceChannel registration | ✅ | Unit tests (test_watch_channel.py) |
| Feature event ingestion → LiveStateService | ✅ | Unit tests |
| Command dispatch → watch | ✅ | Unit tests |
| Command ack round trip | ✅ | Unit tests |
| Deduplication by eventId | ✅ | Unit tests |
| Sequence-gap diagnostics | ✅ | Unit tests |
| Offline queue (2000 event cap) | ✅ | Unit tests |
| Reconnect with exponential backoff | ✅ | Transport implementation |
| Haptic simulator (pulse timeline) | ✅ | Unit tests |
| All 7 recovery modes | ✅ | Unit tests |
| 18 mock scenarios | ✅ | MockWatchStream |
| Dashboard Watch Device page | ✅ | React component |
| End-to-end mock stream → dashboard | ✅ | demo-watch.ps1 |

## What is NOT verified (real hardware)

| Capability | Status | Required before claiming |
|------------|--------|--------------------------|
| Accelerometer access | ❌ Not verified | Verified SDK + device inspection |
| Gyroscope access | ❌ Not verified | Verified SDK + device inspection |
| Heart-rate sensor access | ❌ Not verified | Verified SDK + device inspection |
| Skin-temperature sensor access | ❌ Not verified | Verified SDK + device inspection |
| Wear detection | ❌ Not verified | Verified SDK + device inspection |
| Haptic actuator (real vibration) | ❌ Not verified | Verified haptic API |
| Watch-to-phone transport | ❌ Not verified | Verified BLE/companion SDK |
| Direct Wi-Fi transport | ❌ Not verified | Verified network stack |
| Background sampling | ❌ Not verified | Verified OS/SDK support |
| Display prompts | ❌ Not verified | Verified display API |
| Button/touch feedback | ❌ Not verified | Verified input API |

## Steps to validate real hardware

1. Obtain verified SDK documentation for the WRD6100 SKU1 DVT1.1.
2. Inspect the device to confirm which sensors and APIs are accessible.
3. Verify each capability against actual device inspection and installed tooling.
4. Update `apps/watch-ingestion/src/capabilities.py` with verified states.
5. Replace `RealWatchAdapterStub` with a real implementation.
6. Run `.\scripts\check-watch-readiness.ps1` to confirm readiness.
7. Update this document with verification results and commit hash.

## Performance targets (goals, not facts)

| Metric | Target | Measured (mock) |
|--------|--------|-----------------|
| Mock event-to-dashboard P95 | < 500ms | See demo-watch.ps1 output |
| Real local event-to-dashboard P95 | < 1s | Not measured (no real hardware) |
| Command-to-haptic-start | < 1s | Not measured (haptic simulated) |

Targets are goals. If a target is missed, the measured result is reported.
Do not alter or hide results.
