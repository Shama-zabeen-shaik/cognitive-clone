# WRD6100 Hardware Notes

**Status: No real hardware binding is implemented or claimed.**

Real WRD6100 access is not configured until verified tooling is available.
All capabilities below are reported as `unknown` in real-hardware mode and
`simulated` in mock mode. No capability is inferred from the device model
name alone.

## Capability Table

| Capability | Verification method | Available | Unavailable | Unknown | Permission required | Live implementation status | Fallback |
|---|---|---|---|---|---|---|---|
| accelerometer | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated 25 Hz |
| gyroscope | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated 25 Hz |
| step_activity | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated step count |
| heart_rate | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated HR trend (not raw BPM) |
| skin_temperature | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated trend (not raw °C) |
| wear_detection | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated wear state |
| battery | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated 0.0–1.0 |
| haptic_actuator | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | HapticSimulator: pulse timeline only |
| display_prompts | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | None |
| button_feedback | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | None |
| background_sampling | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | Mock: simulated continuous |
| phone_relay | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | MobileRelayWatchTransport (simulated) |
| ambient_light | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | None |
| direct_wifi | Device inspection / SDK docs | — | — | ✓ | — | Not implemented | None |

## Legend

- **Verified on real hardware**: Not applicable — no real hardware binding exists.
- **Verified in simulator**: All mock capabilities are verified in the mock stream.
- **Implemented but unverified**: Not applicable.
- **Unsupported**: Not determined — requires device inspection.
- **Not attempted**: All real hardware bindings.

## To implement real hardware support

1. Obtain verified SDK documentation for the WRD6100 SKU1 DVT1.1.
2. Verify each capability against actual device inspection and installed tooling.
3. Update `src/capabilities.py` to reflect verified states.
4. Replace `RealWatchAdapterStub` with a real implementation.
5. Update `docs/watch-real-device-validation.md` with verification results.
6. Update this table.

## Debug board

Debug board: 25-63742-P1 PWB Sub Debug Board QRD V5.0

No debug board procedures are implemented or claimed. Procedures must be
verified against actual board documentation before implementation.
