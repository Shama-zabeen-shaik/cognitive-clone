# RB3 Gen 2 Vision Kit Hardware Notes

**Status: physical USB ADB live path verified on 2026-08-06.**

Target identity:

- ADB serial: `eb38449`
- Device tree: `Qualcomm Technologies, Inc. Robotics RB3gen2 addons vision mezz platform`
- OS: `Qualcomm Linux 1.8-ver.1.0`
- Camera source: GStreamer `qtiqmmfsrc`, camera 0
- ML runtime: `qtimltflite` with the external QNN HTP delegate

## Verified capabilities

| Capability | State | Physical verification |
|---|---|---|
| camera_frame_capture | verified_available | Camera 0 produced 1280x720 NV12 samples through `qtiqmmfsrc` |
| ambient_light_estimation | temporarily_unavailable | A live uncalibrated 0-1 brightness index is produced; physical lux is not claimed |
| motion_load_estimation | verified_available | Derived from successive 16x9 luma fingerprints on-device |
| presence_detection | verified_available | HRNetPose returned 17 keypoints at 0.66-0.70 mean confidence for a person in view |
| posture_proxy_estimation | temporarily_unavailable | Pose is available, but slouch/head-forward calibration is pending |
| npu_inference | verified_available | HRNetPose w8a8 ran through the QNN TFLite HTP delegate |
| on_device_frame_discard | verified_available | Five-event live run measured 5 captured / 5 discarded; invariant held |
| background_capture | unknown | Foreground agent works; no persistent service is installed |
| direct_wifi | verified_unavailable | Only loopback was exposed during validation; USB ADB is the active transport |

## Runtime assets

The ignored `apps/rb3-vision-context/.runtime/` directory contains the
Qualcomm manifest-pinned HRNetPose files deployed by `run-rb3-live.ps1`:

| File | SHA-256 |
|---|---|
| `hrnet_pose_quantized.tflite` | `2FC8BD84D013B50280635F90541CA8B4CFEB4638E20A4F49235740F8C31E1C25` |
| `hrnet_pose.json` | `49749FD4E40D97BAE7CA50DDDE7D363D99EFE458F49EAA4A2D778ABA5BFFA8DC` |
| `hrnet_settings.json` | `B486CBBF68CC42B8DCA33E27A9988C7938B01D086AC2DF690B879670D845CBF4` |

Model source: Qualcomm HRNetPose, pinned by the image's installed sample
manifest to commit `dbfe1866bd2dbfb9eecb32e54b8fcdc23d77098b`.

## Run

```powershell
.\scripts\check-rb3-readiness.ps1 -AdbSerial eb38449
.\scripts\run-rb3-live.ps1 -Serial eb38449
```

Camera output is warmed up before publication. The device agent retains only
a coarse 16x9 luma fingerprint between frames and reduces pose metadata to
counts/confidence. Pixel buffers and keypoint coordinates never cross ADB.

## Remaining work

- Calibrate posture proxies against a documented neutral baseline.
- Calibrate brightness to lux only if a suitable reference procedure is added.
- Implement and verify pause/resume/recalibrate command acknowledgements for
  the physical adapter.
- Package the foreground agent as an opt-in persistent service if required.
