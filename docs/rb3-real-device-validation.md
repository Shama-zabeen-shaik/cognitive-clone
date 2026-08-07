# RB3 Gen 2 Vision Kit Real-Device Validation

## Result

Physical RB3 Gen 2 ingestion has been validated over USB ADB and direct Wi-Fi.
The validation on 2026-08-06 used device `eb38449`, Qualcomm Linux
`1.8-ver.1.0`, camera 0, and Qualcomm HRNetPose w8a8 through the QNN TFLite HTP
delegate. The background service later registered over Wi-Fi as
`rb3gen2-live` and acknowledged remote pause/resume controls.

The live path is:

```text
qtiqmmfsrc camera 0
  -> on-device brightness/motion derivation -> discard/unmap
  -> on-device HRNetPose HTP inference -> keypoint count/confidence reduction
  -> scalar-only stream (USB ADB recovery path or device-side Wi-Fi service)
  -> DirectBackendRb3Transport / direct device WebSocket
  -> WS /api/v1/devices/rb3/ws
  -> LiveStateService
```

No pixel buffers or pose coordinates leave the target.

## Measured validation

| Check | Result |
|---|---|
| Device identity/OS probe | Passed |
| Camera 0, 1280x720 NV12 | Passed |
| On-device brightness index | Passed; approximately 0.30 during validation |
| On-device motion index | Passed; approximately 0.002-0.017 while mostly idle |
| HRNetPose via QNN HTP | Passed |
| Positive person-in-view result | 17 keypoints, 0.66-0.70 mean confidence |
| Backend acknowledgements | 5/5 accepted |
| Event acknowledgement latency | p50 42 ms, p95 79 ms, mean 48.6 ms |
| Frame discard invariant | 5 captured / 5 discarded, held |
| Source labeling | `source_mode: live` |
| Placeholder physical lux | Suppressed; only `ambient_brightness` is emitted |
| Direct Wi-Fi registration | Passed |
| Background-service control | Pause and resume both acknowledged `COMPLETED` |

The latency values are one local five-event run, not a production guarantee.

## Automated coverage

- 60 RB3 module tests pass, including physical payload mapping and WebSocket
  acknowledgement routing.
- 16 backend RB3 channel tests pass.
- Mock scenarios remain explicitly labeled `simulated`.

## Current qualification and recovery boundary

The Wi-Fi service connection and its feature stream are separate health
signals. A service heartbeat can remain available while the child camera/pose
agent has stopped producing features. The dashboard therefore marks RB3 as
non-contributing when `last_feature_at` is missing or stale even if the socket
is connected.

On 2026-08-06, after a backend restart, the Wi-Fi service reconnected and
acknowledged pause/resume, but the child feature stream did not recover. USB
ADB is required to inspect the board journal/camera process for this incident;
do not describe that run as full background-capture success.

## Not yet claimed

- Physical lux calibration
- Calibrated slouch/head-forward posture scores
- Long-duration direct Wi-Fi stability
- Automatic recovery of every camera/pose child-process failure
- Medical, diagnostic, emotion, identity, or productivity inference

## Reproduce

Start the backend and run:

```powershell
.\scripts\check-rb3-readiness.ps1 -AdbSerial eb38449
.\scripts\run-rb3-live.ps1 -Serial eb38449 -MaxEvents 5
```

See `apps/rb3-vision-context/docs/hardware-notes.md` for asset checksums and
the current capability table.
