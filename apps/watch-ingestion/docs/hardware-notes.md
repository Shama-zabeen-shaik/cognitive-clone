# Hardware Notes — WRD6100 SKU1 DVT1.1

Notes on the target hardware for the watch-ingestion module. This is a
DVT1.1 (design validation test) unit, not a production SKU — treat any
values below as subject to change.

## Devices in scope

- **Watch:** WRD6100 SKU1 DVT1.1
- **Debug board:** 25-63742-P1 PWB Sub Debug Board QRD V5.0

## What this document is not

This is not a flashing guide, debug procedure, or SDK reference. No
proprietary flashing steps, debug-board wiring, or undocumented API
calls are described here or implemented in this module — see
`real_watch_adapter_stub.py`, which explicitly refuses to run until
verified tooling exists. Anything below marked TBD requires that
verified tooling/documentation before it can be filled in.

## Known constraints (from the allowed/forbidden output lists)

- The watch may not expose HR, skin temperature, or ambient light on
  every unit/firmware combination — the pipeline treats all three as
  optional and reports `unavailable`/`None` rather than guessing when
  a channel isn't present. See `hr_signal_quality` in the integration
  contract.
- Battery level reporting is likewise optional
  (`battery_level_if_available`).

## Open items (TBD — verify against real device/SDK)

- Pairing/companion-app requirement and transport (BLE profile vs.
  vendor SDK) — see `docs/device-integration.md` in the repo root.
- Actual sample rate and units for accelerometer, HR, and skin-temp
  channels on this DVT unit.
- Whether the 25-63742-P1 debug board is used for anything beyond
  bench power/logging during development (no debug-board protocol is
  assumed or implemented here).
- Firmware version this DVT1.1 unit ships, and whether it changes
  channel availability.

## Current status

Mock-only. See `../src/mock_watch_stream.py` for the synthetic data
path used for all current development and demos, and
`../src/real_watch_adapter_stub.py` for the placeholder that will back
a real connection once the items above are resolved.
