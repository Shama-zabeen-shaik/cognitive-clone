# RB3 Gen 2 Vision Kit Real-Device Validation

## Status

**No real hardware binding is implemented or claimed.**

Real RB3 access is not configured until verified tooling is available. No
camera device path, no QIM/QNN SDK invocation, and no NPU execution have
been verified against actual device documentation, installed tooling, or
files present in this repository. All RB3 data in the current
implementation is simulated (`source_mode: simulated`).

## What is verified (mock path)

| Component | Verified | Method |
|-----------|----------|--------|
| Rb3DeviceChannel registration | ✅ | Unit tests (test_rb3_channel.py) |
| Feature event ingestion → LiveStateService | ✅ | Unit tests |
| Command dispatch → RB3 | ✅ | Unit tests |
| Command ack round trip | ✅ | Unit tests |
| Deduplication by eventId | ✅ | Unit tests |
| Sequence-gap diagnostics | ✅ | Unit tests |
| Offline queue (2000 event cap) | ✅ | Unit tests |
| Reconnect with exponential backoff | ✅ | Transport implementation |
| CAPTURE → DERIVE → DISCARD frame pipeline invariant | ✅ | Unit tests (test_frame_pipeline.py) |
| Confidence gating by presence | ✅ | Unit tests |
| Capture pause/resume control | ✅ | Unit tests (test_command_handler.py) |
| 13 mock scenarios | ✅ | MockRb3Stream |
| Dashboard RB3 Vision Kit page | ✅ | React component |
| End-to-end mock stream → dashboard | ✅ | demo-rb3.ps1 |

## What is NOT verified (real hardware)

| Capability | Status | Required before claiming |
|------------|--------|--------------------------|
| Camera frame capture | ❌ Not verified | Verified camera device path + SDK |
| Ambient light estimation (real sensor) | ❌ Not verified | Verified SDK + device inspection |
| Motion load estimation (real sensor) | ❌ Not verified | Verified SDK + device inspection |
| Presence detection (real vision model) | ❌ Not verified | Verified vision-pipeline SDK |
| Posture-proxy estimation (real vision model) | ❌ Not verified | Verified vision-pipeline SDK |
| NPU inference (QIM/QNN) | ❌ Not verified | Verified QIM/QNN SDK availability and execution |
| Background capture service | ❌ Not verified | Verified OS/SDK support |
| Direct Wi-Fi transport | ❌ Not verified | Verified network stack |

## Steps to validate real hardware

1. Obtain verified SDK/API documentation for the RB3 Gen 2 Vision Kit
   camera device path, vision-pipeline SDK, and NPU inference bindings.
2. Inspect the device to confirm which sensors, camera paths, and SDK
   entry points are actually accessible.
3. Verify each capability against actual device inspection and installed
   tooling — never infer availability from the device model name alone.
4. Update `apps/rb3-vision-context/src/capabilities.py` with verified states.
5. Replace `RealRb3AdapterStub` with a real implementation that preserves
   the capture→derive→discard invariant in `frame_pipeline.py`.
6. Run `.\scripts\check-rb3-readiness.ps1` to confirm readiness.
7. Update this document with verification results and commit hash.

## Performance targets (goals, not facts)

| Metric | Target | Measured (mock) |
|--------|--------|-----------------|
| Mock event-to-dashboard P95 | < 500ms | See demo-rb3.ps1 output |
| Real local event-to-dashboard P95 | < 1s | Not measured (no real hardware) |
| Command-to-ack | < 1s | Measured in mock (near-instantaneous, software-only) |

Targets are goals. If a target is missed, the measured result is reported.
Do not alter or hide results.
