# Verified Baselines

Known-good, executable reference states. Each one was observed working on real hardware before it
was committed. These are recovery points, not works in progress — do not edit anything here.

## `blink-routerbridge/`

Arduino's official **Blink LED** example, which is also the canonical RouterBridge reference
implementation (there is no example named for RouterBridge — see `feedback/issue-log.md`, CC-023).

**Provenance.** Copied from the read-only bundled example via App Lab's *Copy and edit app*, then
extracted with *Export App* (**"Include data associated with the app" unchecked**). Source code is
unmodified.

**Licence.** `python/main.py` and `sketch/sketch.ino` are © Arduino s.r.l. and/or its affiliated
companies, licensed **MPL-2.0**, per their SPDX headers. Those headers must be preserved. This is
vendored third-party code and is not covered by this repository's own licence.

**Verified on 2026-08-03** — Dell Latitude 7455 (Snapdragon X Elite, Windows 11 ARM64), Arduino
App Lab 0.9.0, UNO Q. Build, upload and app launch all succeeded; the onboard LED blinked at
approximately 1 s intervals; pressing Stop halted it. First-run build + upload + start took
approximately 1 min 46 s.

**Validates:** Python → RouterBridge → STM32 → physical LED.
**Does not validate:** STM32 → Python events, `notify()` semantics, throughput, host-to-board
application data (B5), or any Modulino integration.

### Files

| Path | Purpose |
| --- | --- |
| `blink-routerbridge-baseline.zip` | The **exact export artifact**. Keep it — App Lab imports `.zip`, so this is what a recovery consumes |
| `blink-routerbridge/` | The same archive unpacked, so changes are reviewable in diffs |

Both are kept deliberately. The unpacked tree exists to be read; the archive exists to be restored.
Re-zipping the tree by hand risks producing a structure App Lab will not import.

### Recovery procedure

A `git checkout` restores files. **It does not reflash the board** — firmware persists on the STM32
and survives a checkout, so a clean working tree proves nothing about the hardware.

```
checkout  →  import the .zip into App Lab  →  build  →  upload  →  verify the LED blinks
```

A baseline is valid only when three states correspond to the same source revision: the **Git
revision**, the **App Lab project**, and the **firmware programmed onto the board**. They drift
independently. Reconcile all three, or treat the tag as untrusted.
