# RB3 Gen 2 Vision Kit Hardware Notes

**Status: No real hardware binding is implemented or claimed.**

Real RB3 access is not configured until verified tooling is available. No
camera device path, no QIM/QNN SDK invocation, and no NPU execution have
been verified against actual device documentation, installed tooling, or
files present in this repository. All capabilities below are reported as
`unknown` in real-hardware mode and `simulated` in mock mode. No capability
is inferred from the device model name alone.

## Capability Table

| Capability | Verification method | Available | Unavailable | Unknown | Permission required | Live implementation status | Fallback |
|---|---|---|---|---|---|---|---|
| camera_frame_capture | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: synthetic scalar signal (never pixels) |
| ambient_light_estimation | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated lux value |
| motion_load_estimation | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated motion load |
| presence_detection | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated presence ratio |
| posture_proxy_estimation | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated posture-proxy score |
| npu_inference | QIM/QNN SDK verification | — | — | ✓ | — | Not implemented | None — no NPU inference is claimed |
| background_capture | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | None |
| direct_wifi | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | None |
| on_device_frame_discard | Architectural invariant (frame_pipeline.py) | ✓ (in mock) | — | — | — | Implemented in mock pipeline | Enforced by FramePipeline.process() |

## Legend

- **Verified on real hardware**: Not applicable — no real hardware binding exists.
- **Verified in simulator**: All mock capabilities are exercised by the mock stream and its tests.
- **Implemented but unverified**: Not applicable.
- **Unsupported**: Not determined — requires device inspection.
- **Not attempted**: All real hardware bindings (camera device path, QIM/QNN SDK, NPU execution).

## To implement real hardware support

1. Obtain verified SDK/API documentation for the RB3 Gen 2 Vision Kit
   camera device path, vision-pipeline SDK, and NPU inference bindings.
2. Verify each capability against actual device inspection and installed
   tooling — never infer availability from the device model name alone.
3. Update `src/capabilities.py` to reflect verified states.
4. Replace `RealRb3AdapterStub` with a real implementation that:
   - Uses only verified APIs
   - Preserves the capture -> derive -> discard invariant in
     `frame_pipeline.py` — no raw frame may ever be stored or transmitted
   - Reports capabilities as `verified_available` only after actual
     verification
5. Update `docs/rb3-real-device-validation.md` with verification results.
6. Update this table.

## Privacy architecture constraint on any future real implementation

Any real hardware adapter MUST preserve the frame_pipeline.py invariant:
`frames_captured == frames_discarded` at all times, and MUST NOT introduce
any code path that stores, logs, or transmits a raw frame or image buffer.
See `docs/privacy-model.md`.
