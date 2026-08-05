# App Lab Applications

Verified App Lab projects for the Arduino UNO Q, exported from App Lab and vendored here.

Each entry is kept twice, deliberately:

- `<name>.zip` — the **exact export artifact**. App Lab imports `.zip`, so this is what a recovery
  consumes. Re-zipping the unpacked tree by hand risks a structure App Lab will not import.
- `<name>/` — the same archive unpacked, so changes are reviewable in diffs.

`.gitattributes` marks these paths so line endings are not normalised and the archives round-trip
verbatim.

## Contents

| App | Stage | Proves |
| --- | --- | --- |
| `stage2-notify-test` | 2 | STM32 → Python event delivery via `Bridge.notify()`, with the Python → STM32 path intact |
| `stage3-roundtrip-test` | 3 | Bidirectional acknowledgment-gated RouterBridge round trip: packed single-argument events, a readiness handshake, and `provide_safe()`, proven both directions |
| `seventh-sense-sensors` | 4 (production) | Unified six-module initialization, all five verified sensor/output modules, RouterBridge, and board→Windows ingestion over direct LAN. **Not yet exported/vendored as a frozen `.zip`** — still active development (Knob intermittency, Windows→board control open), unlike the frozen stages above. See its own [`README.md`](seventh-sense-sensors/README.md). |

## `stage2-notify-test`

Derived from Arduino's official Blink RouterBridge example — see `baseline/blink-routerbridge/` —
via *Copy and edit app*. Two files differ from that baseline: `python/main.py` and
`sketch/sketch.ino`. `app.yaml` differs only in the project name, which App Lab wrote during the
copy. All other files are byte-identical to the baseline.

The sketch emits `Bridge.notify("mcu_tick", counter)` once per second from `loop()` using a 32-bit
monotonic counter. Python registers `Bridge.provide("mcu_tick", …)`; that handler does nothing but
enqueue to a `queue.Queue`, and all validation and printing happen in the app loop. The counter is
what makes the test meaningful — it detects silent drops and reordering, which matters because
oversized `notify()` payloads are dropped without error.

**Verified 2026-08-03** on the demo hardware. 60 consecutive gap-free events at 1 Hz, final output
`STAGE2_NOTIFY_PASS consecutive=60 gaps=0`, blink functional throughout, clean shutdown, no errors.

**Known cosmetic defect.** `python/main.py` carries a duplicated SPDX header block. It was present
in the code that was actually built, uploaded and verified, so it is preserved here rather than
corrected — the vendored artifact must match what ran. Fix it at the next stage that edits this
file and re-verifies it.

**Licence.** Derived from Arduino s.r.l. code licensed **MPL-2.0**. SPDX headers are retained and
must not be removed. This is vendored third-party work and is not covered by this repository's own
licence.
