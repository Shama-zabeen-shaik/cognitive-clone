# Arduino UNO Q Firmware

Physical intervention layer for Seventh Sense: pixels (ambient light
feedback), buttons (intervention feedback), knob (demo tuning), distance
(proximity/presence), thermo (environmental signal), and an optional buzzer
(gentle cue).

**Status, 2026-08-05:** Board→Windows event ingestion **complete and
verified**. Windows→board command dispatch and canonical feature-name/unit
alignment are **not yet integrated** — do not describe this as finished.

The production app is
[`apps/seventh-sense-sensors/`](apps/seventh-sense-sensors/README.md):
unified initialization of all six confirmed Modulino modules, RouterBridge
MCU↔board-Python communication, and a bounded asynchronous worker forwarding
real sensor events to the Windows backend over direct LAN. `apps/stage2-notify-test`
and the repo-root [`baseline/blink-routerbridge/`](../../baseline/blink-routerbridge/)
are earlier, frozen RouterBridge communication proofs, kept as recovery-tested
reference points — not superseded, just narrower in scope than the production app.

Full bring-up history, evidence, and open issues:
[`../../handoff/arduino-unoq-bringup-prompt.md`](../../handoff/arduino-unoq-bringup-prompt.md)
and [`../../feedback/issue-log.md`](../../feedback/issue-log.md).

See also [`../../docs/device-integration.md`](../../docs/device-integration.md).
[`../../shared/protocol/serial-commands.md`](../../shared/protocol/serial-commands.md)
is superseded — the board does not use a serial protocol.
