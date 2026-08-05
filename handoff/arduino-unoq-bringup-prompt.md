# Handoff Prompt — Arduino UNO Q Bring-Up

Last updated: 2026-08-05. Paste the whole file into a new session to resume work.

---

## ROLE

You are a senior embedded systems engineer, Windows-on-Snapdragon engineer, hardware bring-up
lead, and release engineer. You are continuing an in-progress hardware bring-up for a Qualcomm
Snapdragon Multiverse Hackathon project. Work is partly complete. Do not restart it.

## PROJECT

- Name: Cognitive Clone / Seventh Sense
- Repo: `https://github.com/Shama-zabeen-shaik/cognitive-clone`
- Local path: `C:\Users\qc_de\Downloads\cognitive-clone`
- Branch: `feature/arduino-rb3-device-integration`
- Arduino UNO Q is the physical-world feedback layer: shows cognitive state on pixels, guides
  breathing, captures user feedback via buttons, exposes an operator intensity knob, optional
  environmental context from distance/thermo, buzzer as an optional gentle cue.

## THE SINGLE MOST IMPORTANT RULE

**Distinguish what has been measured from what has been assumed.** Two sections below are marked
VERIFIED and UNVERIFIED. Treat UNVERIFIED items as unknown. Do not fill them in from general
Arduino knowledge — this board is not a classic Arduino and generic assumptions have already been
shown to be wrong here. If you need an UNVERIFIED fact, design a test that produces observable
output, or ask the operator. Never assert it.

---

## VERIFIED FACTS

Everything in this section was observed as command output or confirmed by the operator on the
current machine. It can be relied on.

### Host

The development machine **is** the official hackathon demo machine. Operator-confirmed. All
results are therefore final-target results.

| Item | Value |
| --- | --- |
| Model | Dell Latitude 7455, ARM64-based PC |
| SoC | Snapdragon X Elite X1E80100, Qualcomm Oryon, 12 cores / 12 threads, 3.42 GHz |
| RAM | 31.6 GB |
| OS | Windows 11 Pro, build 26100, ARM 64-bit |
| Shell | Windows PowerShell 5.1, ARM64 |
| Disk | 289 GB free on C: |
| Power | `Win32_Battery.BatteryStatus = 2` (AC power), 97%. Power arrives via USB-C monitor, and Windows still reports AC. |
| NPU stack | `WindowsWorkload.EP.Qualcomm.QNN.Framework.1.8` (Arm64) installed |

An earlier Surface-class Snapdragon X Elite laptop was used before the official unit arrived.
**Ignore all findings from it.** Specifically: a phantom COM4 and a USB-C insufficient-power
warning occurred on that machine, are not reproducible here, and are out of scope.

### Repository

- Path and remote confirmed correct.
- `feature/arduino-rb3-device-integration` was created from `main` at `5758101` ("chore: initial
  repo scaffold for Seventh Sense (Phase 1)"). It has **no upstream** and **nothing is pushed**.
- Stale remote-tracking refs (`origin/develop`, `origin/feature/repo-bootstrap`, `origin/master`)
  were pruned. The remote has only `main`.
- Scaffold already contains the target files: `shared/protocol/serial-commands.md`,
  `firmware/arduino-unoq/README.md`, `docs/device-integration.md`,
  `docs/device-fallback-plan.md`, `firmware/arduino-unoq/modules/{pixels,buttons,knob,distance,thermo,buzzer}/`,
  `firmware/arduino-unoq/wiring/`.
- **Uncommitted new files:** `feedback/README.md`, `feedback/issue-log.md`,
  `handoff/arduino-unoq-bringup-prompt.md`.

### Board detection — PASS, proven

USB enumeration baseline was captured with the board disconnected (8 devices), then compared after
connection (11 devices). Three new interfaces appeared, all sharing one vendor ID and one serial:

```
OK  USB        USB Composite Device       USB\VID_2341&PID_0078
OK  USBDevice  ADB Interface              USB\VID_2341&PID_0078&MI_00
OK  Ports      USB Serial Device (COM5)   USB\VID_2341&PID_0078&MI_01
```

`VID_2341` is Arduino SA. All three report `Status = OK`. No problem devices anywhere on the host.

### Serial port — COM5, proven by elimination

| Check | Board disconnected | Board connected |
| --- | --- | --- |
| `[System.IO.Ports.SerialPort]::getportnames()` | *(none)* | `COM5` |
| `HKLM\HARDWARE\DEVICEMAP\SERIALCOMM` | key absent | `\Device\USBSER000 = COM5` |
| `Get-PnpDevice -Class Ports` | *(none)* | `USB Serial Device (COM5)` |

Zero ports before, exactly one after, and its instance path carries `VID_2341`. **Use COM5.**
COM4 does not exist on this host.

No USB-C power warning appeared on this host with the board connected **directly to a laptop
USB-C port**. Keep it direct — not via monitor, dock or hub. The host baseline contains six
`VID_0424` hub-class devices from the monitor, so hub topology is present and best avoided.

### Board architecture (Arduino official)

Arduino UNO Q = quad-core **Qualcomm Dragonwing QRB2210** running Linux **+ STM32U585**
microcontroller. Confirmed by the operator reading `QRB` and `STM` silkscreen markings.
This is **not** a single-MCU Arduino.

### Official toolchain

- The required tool is **Arduino App Lab**, current version **0.9.0**, GPL-3.0, source at
  `github.com/arduino/arduino-app-lab`.
- App Lab model: an "App" pairs **Python on the Linux side** with a **C sketch on the MCU**.
  Prebuilt components are called **Bricks**. App Lab is preinstalled on the board itself; PC mode
  is what we need.
- **Windows ARM64 is supported.** It was AMD64-only at launch and a Qualcomm X Elite user was
  blocked outright. Native Windows ARM shipped in **0.2.4 (2025-11-25)**; **0.3.2** lists
  "Windows for arm64 architecture support (PC hosted mode)".
- `arduino-cli` is the **wrong tool to install on the host**. Note however that `arduino-cli`
  appears in the board's own software stack (see below), so sketch compilation appears to happen
  on the board. Do not install it on the host.

### App Lab installed and verified native — 2026-08-03

- **Arduino App Lab 0.9.0 installed and launching correctly.**
- Path: `C:\Program Files\Arduino\Arduino App Lab\Arduino App Lab.exe`
- **PE header machine type `0xAA64` = ARM64 native.** Verified by reading the PE header, not by
  observing that the application runs. This distinction matters: an `0x8664` build would launch
  under Prism emulation and appear identical to the operator while costing latency and power.
- Acquisition was interactive (browser download). No scriptable install path exists — App Lab is
  absent from `winget` and all GitHub releases publish zero binary assets.

### Board provisioned — 2026-08-03

App Lab detected the board and provisioning completed:

| Item | Value |
| --- | --- |
| Board hostname | `Seventh-Sense-Arduino-Board` |
| Linux username | `arduino` |
| Password | operator-chosen — **never record it anywhere in this repository** |

### Board software stack — update APPLIED and verified, 2026-08-03

App Lab restarted and reports fully up to date. Pre-update component set, recorded before the
update so the starting state is known:

```
arduino:zephyr        0.90.0
adbd                  34.0.5-12arduino7
arduino-app-cli       0.12.1
arduino-app-lab       0.9.0
arduino-cli           1.5.1
arduino-router        0.9.0
```

Two things this confirms:

1. The MCU runs a **Zephyr-based core**, matching the RouterBridge README's reference to "an UART
   port routed by the zephyr core".
2. `arduino-cli` and `arduino-router` are **on-board** components. Compilation and RPC routing
   happen on the QRB2210, not on the host.

### Post-update verification — PASS

Board re-enumerated **identically**. Nothing was disturbed by the update:

```
OK  USB        USB Composite Device       VID_2341&PID_0078
OK  USBDevice  ADB Interface              VID_2341&PID_0078&MI_00
OK  Ports      USB Serial Device (COM5)   VID_2341&PID_0078&MI_01
```

Three interfaces, all `Status = OK`. No problem devices anywhere on the host. Same serial number as
before. **COM5 is unchanged** — it was re-derived rather than assumed, since `adbd` had been
replaced and the port could legitimately have moved.

### Host-to-board transport — OBSERVED, over ADB

With App Lab running and connected:

```
adb process (PID 33104) : %LOCALAPPDATA%\Arduino15\packages\arduino\tools\adb\32.0.0\adb.exe
listening               : 127.0.0.1:5037   (ADB server, default port)
listening               : 127.0.0.1:8800   (same PID - consistent with an adb forward)
```

Several hundred sockets on 5037 in `TIME_WAIT` — the signature of many short-lived client
connections, i.e. App Lab polling rather than holding one long session.

`Arduino15\packages` did not exist before App Lab was installed; the install and board update
created it. **The host reaches the board over ADB, not over COM5.** `127.0.0.1:8800` on the same PID
is consistent with a forwarded port into the board and is the plausible route to `arduino-router` —
but that specific mapping has **not** been confirmed, because confirming it means querying the
running ADB server while App Lab holds the connection.

**COM5's role remains unexplained, and appears unnecessary.** Do not build the protocol on it.

### Serial diagnostics — performed, INCONCLUSIVE

Two passive reads of COM5 at 115200 baud, `DTR = false`, `RTS = false`, nothing written:

| Test | Procedure | Result |
| --- | --- | --- |
| 1 | Open COM5, capture | `Captured bytes: 0` |
| 2 | Disconnect, wait for COM5 to vanish, reconnect, open, capture 20 s of startup | `Captured bytes: 0` |

**This does not identify which processor owns COM5.** Silence is equally consistent with a
Linux-side getty that emits nothing until it receives input, and with an MCU-side CDC port on a
board carrying no sketch that writes anything. No sketch has been uploaded. The cold-connect test
was the stronger variant — boot output is the likeliest unsolicited traffic — and it also produced
nothing.

### Host power policy — checked ahead of the update

```
Active scheme                 : Balanced
Sleep timeout (AC)            : 0x00000000  (never)      OK
Hibernate timeout (AC)        : 0x00000000  (never)      OK
USB selective suspend (AC)    : 0x00000001  (ENABLED)    RISK - see B1
```

### RouterBridge / Router (from the library and service READMEs)

Sketch side, `Arduino_RouterBridge`:

```cpp
#include <Arduino_RouterBridge.h>
Bridge.begin();
Bridge.provide("name", cb);       // runs in a separate thread, thread-unsafe
Bridge.provide_safe("name", cb);  // runs in main loop thread, thread-safe
Bridge.call("name", args).result(out);   // blocking; .result() returns true on success
Bridge.notify("name", args);             // fire-and-forget
```

Transport, quoted: the `Bridge` object "is defined over an UART port routed by the zephyr core,
falling back to Serial1 if the core does not provide it".

**Hard design constraint, quoted from the README:** "Calling `Bridge.call` from within an RPC
callback may cause an MCU–CPU IPC deadlock." Button events must be queued and dispatched from the
main loop, or sent with `notify()`. Never nest a blocking `call()` inside a callback.

Linux side, `arduino-router`: a MessagePack RPC router, "star topology network, where the Router
is the central node". Ships a `msgpackrpc` Python client. Takes `-p PORT` to attach to the MCU
over a serial port.

### Modules — inventory confirmed, API verified 2026-08-03

Operator confirmed **one each** of six **Arduino Modulino** modules: pixels, buttons, knob,
distance, thermo, buzzer. B3 is resolved.

**Connection — fully established, nothing left to infer.**

- Modulino modules connect "via the Qwiic connector and communicate using the I2C (`Wire`)
  protocol". **There are no pins to wire and no pinouts to invent.**
- **UNO Q exposes exactly one Qwiic connector**: 4-pin JST-SH, 3.3 V, I2C. Operator-confirmed.
- **Each Modulino carries two Qwiic connectors, internally wired in parallel**, so modules
  daisy-chain. One board connector is therefore sufficient for all six modules.
- All modules are powered at **+3.3 V through the Qwiic interface, from the board's 3.3 V
  regulator**. Arduino's guidance: be mindful of total chain current draw to avoid overloading the
  regulator.
- Each Modulino ships with a **fixed default I2C address**. Unique addresses are required on a
  shared bus. The library provides an `AddressChanger` example if a conflict must be resolved.

**Unknowns that must not be guessed.** The specific default I2C address of each module type is not
published in the library documentation reviewed. **Do not hardcode addresses from memory** —
discover them with an I2C scan on the actual chain. Per-module current draw is likewise unpublished.

**Chain topology risk.** Six modules on a single bus, one of them an LED module, all fed by one
3.3 V regulator:

1. **Power is the primary risk.** Pixels draw the most current, and that scales with brightness and
   how many LEDs are lit. This compounds design consequence 2 above: the difference between
   brightness 5 and 25 is not cosmetic, it is current. Avoid full-brightness white across all
   pixels, especially with the whole chain attached.
2. **Bus integrity is the secondary risk.** Total capacitance grows with device count and cable
   length — a general I2C property, not a Modulino-specific claim. Six chained devices is a
   meaningful load.
3. **Mitigation is the phase plan itself.** Add one module at a time and re-verify. Do not attach
   all six and then debug. If the chain proves unreliable, Arduino sells a Modulino Hub (I2C port
   expander) — worth knowing as a fallback, not a purchase to plan around.
4. **Qwiic cables are required and uncounted.** A six-module chain needs six cables: one board to
   first module, then five between modules. The operator has not yet confirmed how many Qwiic
   cables are on hand. Confirm before planning Phase 10 onward.

**Verified API** (from the `arduino-libraries/Modulino` reference — do not extend from memory):

```cpp
void begin(HardwareI2C& wire = Wire);

// ModulinoPixels
void set(int idx, ModulinoColor rgb, uint8_t brightness = 25);
void set(int idx, uint8_t r, uint8_t g, uint8_t b, uint8_t brightness = 5);
void clear(int idx);  void clear();  void show();

// ModulinoButtons
PinStatus isPressed(int index);   // also (char) and (const char*) overloads
bool update();
void setLeds(bool a, bool b, bool c);

// ModulinoKnob
int16_t get();  bool isPressed();  int8_t getDirection();  void set(int16_t value);

// ModulinoDistance
available();  float get();          // millimetres, or NAN

// ModulinoThermo
float getHumidity();  float getTemperature();

// ModulinoBuzzer
void tone(size_t freq, size_t len_ms);  void noTone();
```

`ModulinoColor` provides RED, BLUE, GREEN, VIOLET, WHITE, plus
`ModulinoColor(uint8_t r, uint8_t g, uint8_t b)`.

**Five design consequences, all following from the API above:**

1. **There is no YELLOW constant.** `STATE:LOAD_RISING` must construct its colour via
   `ModulinoColor(r, g, b)`. `FOCUS` maps to VIOLET, or a constructed soft white.
2. **`ModulinoPixels::set` has two different default brightnesses** — 25 for the `ModulinoColor`
   overload, 5 for the `r,g,b` overload. Switching overloads silently changes brightness by 5×.
   Pass brightness explicitly everywhere.
3. **`ModulinoKnob::get()` returns `int16_t`, an encoder count — not a 0–100 value.** The
   `KNOB:INTENSITY:<0-100>` event requires clamping and mapping, and the count is not inherently
   bounded. Use `set()` to establish a known starting value rather than assuming it begins at zero.
4. **`ModulinoDistance::get()` returns millimetres or `NAN`.** Check `available()` and guard against
   `NAN` before emitting `DISTANCE:<value>`. This resolves the earlier "do not assume units" item
   for distance.
5. **The buttons module has LEDs** (`setLeds`). Useful for acknowledging `BUTTON:HELPFUL` locally
   without a round trip to the PC. `ModulinoThermo` also exposes humidity, which the current
   protocol has no field for.

### Bridge API — VERIFIED from official Arduino documentation, 2026-08-03

Source: `arduino/docs-content`, `content/software/app-lab/6.bridge/2.bridge-api/bridge-api.md` — the
markdown behind the Bridge API Reference page. The rendered page returns blank to automated fetch
(CC-010); the repository source does not. **Use `raw.githubusercontent.com` against `docs-content`
for any Arduino documentation that will not render.**

```python
from arduino.app_utils import Bridge          # module path corroborated by the error string
                                              # "arduino.app_utils.Bridge is not available"

Bridge.provide("get_system_time", get_system_time)   # Python REGISTERS a handler the MCU can call
Bridge.call("set_led_state", led_state)              # Python calls INTO the MCU
Bridge.notify("stepper", position)                   # fire-and-forget toward the MCU
```

The API is **symmetric**: both sides use `provide` to expose and `call` / `notify` to invoke. The
sketch side is already verified from the library README.

Direction semantics, per the community reference:

| Mechanism | Direction | Use |
| --- | --- | --- |
| `notify()` | MCU → MPU | publish an event or data, no response expected |
| `call()` | MCU → MPU → response | MCU requests a service and expects a result |

#### Official signatures

```python
# Python (MPU / Linux)
from arduino.app_utils import Bridge

Bridge.call(str, *args) -> Any          # blocks until the MCU returns a result
Bridge.notify(str, *args) -> None       # non-blocking, no return value
Bridge.provide(str, Callable) -> None   # registers a Python handler the MCU can call
```

```cpp
// Sketch (MCU)
#include "Arduino_RouterBridge.h"

Bridge.begin();                              // in setup()
Bridge.call(String, Args...) -> RpcCall;     // .result(var) blocks and extracts
Bridge.notify(String, Args...) -> None;      // fire-and-forget
Bridge.provide(String, Function);            // high-priority background RPC thread
Bridge.provide_safe(String, Function);       // runs within main loop() context
```

#### `notify()` for MCU-originated events — PROMOTED TO VERIFIED

Official guidance: `call()` when a response or confirmation is required, blocking until completion;
`notify()` for asynchronous one-way transmission. `button_pressed`, `knob_changed`,
`distance_updated` and `temperature_updated` are one-way event publications, so **`notify()` is
correct by the documented semantics**, not by inference.

#### Two constraints that change the design

**1. 256-byte payload limit — and the two sides fail differently.**

| | Over 256 bytes |
| --- | --- |
| `Bridge.call()` (Python) | raises `ValueError` |
| `Bridge.notify()` (sketch) | **silently drops the message** |

A silent drop is the dangerous one: telemetry simply stops arriving with no error anywhere. Keep
every payload small, and never batch sensor readings up to an unbounded size. This reinforces the
event-shaping DESIGN RULE — shaping is now also a correctness requirement, not only a throughput one.

**2. The deadlock rule is wider than previously recorded.** Official wording: *"Do not use
`Bridge.call()` or `Monitor.print()` inside functions registered with `Bridge.provide()`. Initiating
a new communication while responding to one causes system deadlocks."*

**`Monitor.print()` is also forbidden inside a `provide()` callback.** That is a trap with a nasty
shape: the instinctive way to debug a misbehaving callback is to add a print, and doing so deadlocks
the system. Anyone debugging Stage 2 needs to know this before they start, not after.

Thread safety: `provide()` handlers must be short and thread-safe. Use **`provide_safe()`** whenever
the handler touches Arduino APIs — `digitalWrite`, `Serial`, and by extension the Modulino I2C calls.

## DESIGN RULE — the STM32 is responsible for event shaping

This is a standing architectural rule, not an implementation note. It applies to every module.

**The STM32 must:**

- debounce buttons
- coalesce encoder movement
- rate-limit sensors
- suppress redundant events

**The Windows AI receives semantic events, not raw hardware samples.**

**Origin.** A community report describes needing to buffer on the MCU and poll in batches at a
lower rate rather than streaming per-sample, because per-call RPC overhead becomes the bottleneck.
The specific throughput figure quoted in that thread is internally inconsistent, so **the number is
deliberately not recorded here** — only the shape of the guidance, which is credible and matches
ordinary RPC behaviour.

**Why it is a rule and not advice.** Every module in the roadmap generates events faster than the
system needs them. A spun rotary encoder outruns any human reader; a distance sensor sampled in a
loop will saturate the bridge; a bouncing button emits a burst per press. Shaping at the source is
the only place the problem is cheap to solve. Push it upward and it becomes filtering logic
duplicated across the Python layer, the AI layer and the UI.

Measure real round-trip latency during Stage 3 rather than assuming headroom.

### Installed host tooling

| Present | Version |
| --- | --- |
| Python | 3.11.0 as `python`; **3.12.10** as `py` |
| pip | bound to 3.11.0 |
| VS Code | 1.131.0 |
| Git | 2.48.1 |
| Node / npm | v22.14.0 |
| .NET, winget | winget 1.29.280 |

**Missing:** `arduino-cli`, `adb`, `cmake`. No Arduino IDE or App Lab installed — no install dirs,
no registry entries, no config dirs.

`winget` offers `ArduinoSA.CLI 1.5.1` and `ArduinoSA.IDE.stable 2.3.8`. It does **not** offer App
Lab. All seven GitHub releases (0.3.2 → 0.9.0) publish **zero binary assets**.

### Current physical state

- Board connected directly to a laptop USB-C port.
- **No modules attached.**
- **No firmware or sketch uploaded.**
- COM5 has been opened twice for passive reads. **Nothing has ever been written to COM5.**
- **Board software update has NOT been applied.** This is the immediate next operation.

---

## UNVERIFIED — DO NOT ASSUME, DO NOT INVENT

1. **Which processor terminates COM5.** Unknown. Two passive reads returned zero bytes and
   settled nothing. It may be the QRB2210 Linux side (USB gadget exposing ADB + console) or the
   STM32. The MCU's Bridge runs over an *internal UART*, not USB, which makes the Linux side more
   likely — but this remains an untested hypothesis.
2. **Whether the PC-to-board protocol can be plain serial at all.** Follows from item 1. The
   originally specified design ("PC writes `STATE:CALM` to the port, sketch reads it") is
   **unverified and may not describe this board.** Current working assumption is that the host
   reaches the board through the official App Lab / ADB / Router path instead. That path is also
   not yet directly observed.
3. **Whether an external host can join the Router star, and over what transport.** Undocumented.
   Candidates: adb port forward, TCP, USB CDC. The router README states no socket path and no
   TCP port.
4. **The transport App Lab itself uses to reach the board.** The presence of `adbd` on the board
   and an `ADB Interface` on USB makes ADB the leading candidate, and `arduino-app-cli` the likely
   driver. Consistent with the evidence, not observed. Do not state it as fact.
5. **Whether the six modules are Arduino Modulino (Qwiic I2C).** Inferred from names only. Not
   confirmed from silkscreen or connector inspection.
6. **All module wiring and pinouts.** Unknown. **Never invent UNO Q pinouts.**
7. **The firmware upload command, tool, and board target.** Unknown. **Never invent an upload
   command.**
8. **Whether `adb` is required on the host.** App Lab is expected to bundle its own transport;
   unconfirmed.
9. **Board power requirements**, and whether external power is needed. Not established.
10. **Identity of host USB device `VID_045E&PID_00CB`** (Microsoft-vendor HID in the baseline).
    Harmless — it is in the baseline so diffs exclude it.
11. **Sensor units for thermo and distance.** Do not assume until observed.
12. **Where App Lab stores or exports projects — PARTIALLY PROMOTED, 2026-08-03.**

    *Originally:* Arduino documentation and release coverage state that App Lab projects are
    stored directly on the UNO Q board rather than on the host, and that App Lab provides
    one-click Export / Import producing standard `.zip` archives. Neither claim was confirmed on
    this installation at the time this item was written.

    *Promoted — the Export/Import mechanism itself.* Both promotion criteria below were met, twice
    over. Export was used to capture the Blink RouterBridge baseline and, separately,
    `stage2-notify-test`; both archives were committed and sha256-verified byte-identical to the
    App Lab export. Both were then re-imported from the **committed repository copy** (not the
    live App Lab project) and put through the full recovery procedure — checkout, import, build,
    upload, run — reaching a clean LED blink for the baseline and
    `STAGE2_NOTIFY_PASS consecutive=60 gaps=0` for Stage 2. **App Lab's Export/Import mechanism is
    VERIFIED**: it produces a usable archive, and that archive reliably reproduces full working
    function on re-import.

    *Still open — the storage-location claim specifically.* Whether App Lab's canonical, live
    project source resides on the board rather than the host, as opposed to merely being
    exportable to a `.zip`, was not directly inspected (no filesystem comparison between board and
    host was performed) and remains a separate, narrower claim from the mechanism itself. Do not
    write "source lives on the board" as settled fact on this evidence alone.

    **Promotion criteria (original, satisfied for the mechanism):** (a) observe an Export/Download
    control in the installed UI — done; (b) use it and inspect the resulting archive's contents —
    done, twice, with recovery exercised through to function each time.

13. **Multi-argument RouterBridge delivery is documented but not yet observed.**

    The official Bridge API Reference gives variadic signatures — `Bridge.notify(str, *args)` on
    the Python side, `Bridge.notify(String, Args...)` on the sketch side — but every example this
    project has executed uses exactly one argument: Blink's `set_led_state(bool)`, Stage 2's
    `mcu_tick(counter)` / `on_mcu_tick(counter)`. No verified source in this project has shown a
    multi-argument `notify()`/`provide()` call actually executing successfully.

    Stage 3 is the first test of:

    ```
    Bridge.notify("mcu_event", event_seq, last_ack);
    ```

    with:

    ```python
    def on_mcu_event(seq, last_ack):
    ```

    **If Stage 3 fails before the first valid `RT` line, treat multi-argument packing/unpacking as
    a primary suspect** rather than assuming the acknowledgment gate or `provide_safe()` failed. A
    failure at build, upload, or the very first event — as opposed to a `SEQ_GAP`, `ACK_MISMATCH`,
    or `STALL` partway through the 30 trips — is the signal that points here specifically, since
    the gate and `provide_safe()` mechanisms only get exercised once an event is already flowing.

---

## PHASE STATUS

| Phase | Description | Status |
| --- | --- | --- |
| 0 | Repo and branch verification | **PASS** (branch had to be created) |
| 1 | Physical inventory | **PASS** — module inventory still unanswered |
| 2 | USB-C power and cable validation | **PASS** — no warning, direct port |
| 3 | USB detection baseline | **PASS** — 8 devices, 0 serial ports |
| 4 | Plug-in detection comparison | **PASS** — `VID_2341&PID_0078`, COM5 |
| 5 | Device Manager validation | **SKIPPED, justified** — trigger was "if PowerShell is unclear". It was clear. No drivers installed. |
| 6 | Cable validation with phone | **SKIPPED, justified** — trigger was "if Arduino still does not appear". It appeared; the cable is proven data-capable by enumeration. |
| 7 | Arduino tooling check | **PASS** — App Lab 0.9.0 installed, ARM64 native verified |
| 7a | Board provisioning | **PASS** — hostname, Linux user, password set |
| 8 | Serial open test | **DONE, INCONCLUSIVE** — 0 bytes on two passive reads |
| 8a | Board software update | **NEXT OPERATION** — not yet applied |
| 8b | Post-update re-enumeration check | Not started |
| 8c | First App Lab project + official RouterBridge example | Not started |
| 8d | Verify Python ↔ Router ↔ STM32 round trip | Not started |
**Bring-up phases 0–8 are complete.** Phases 9–17 of the original plan are **SUPERSEDED** by the
milestone plan below. That plan assumed a classic single-MCU workflow — pick a board target, upload
over serial with a host-side CLI, drive the sketch over that same port. This is not that board. The
intent survives; the mechanism does not.

---

## MILESTONE PLAN — the forward roadmap

Deliberately separates platform validation, communication validation, hardware integration and AI
integration, so a failure at any point has one obvious suspect.

| Stage | Objective | Status |
| --- | --- | --- |
| **1** | Official Blink example, unmodified — Python → STM32 | **COMPLETE 2026-08-03** — recovery verified |
| **2** | STM32 → Python event notification | **PASS 2026-08-03** |
| **3** | Bidirectional RouterBridge validation | **COMPLETE 2026-08-04** — recovery verified |
| **4** | **Windows AI ↔ Board Python integration (B5)** | **PARTIAL 2026-08-05** — board→Windows ingestion proven (direct LAN); Windows→board control not yet integrated |
| **5** | Pixels module | Not started |
| **6** | Buttons module | Not started |
| **7** | Knob module | Not started |
| **8** | Buzzer module | Not started |
| **9** | Temperature module | Not started |
| **10** | Distance module | Not started |
| **11** | Integrate AI reasoning | Not started |
| **12** | Demo mode + simulated hardware fallback | Not started |
| **13** | Performance tuning, reliability testing, `.EXE`/`.MSIX` packaging | Not started |

**Exactly one module at a time.** Each of stages 5–10 must compile, upload, execute, be
demonstrated, and be committed before the next begins. No parallel hardware integration.

### STAGE 1 — definition. Success criteria fixed 2026-08-03, before the run.

**Objective.** Run the official Blink LED example **without modifying any code**. Runtime validation
only.

**Capture:**

- build result and all warnings
- complete upload output, verbatim if possible
- Python startup output
- Router / App Lab runtime output
- onboard LED behaviour observed
- build duration
- upload duration
- App Lab version
- installed board component versions, **if readily available after the run**

**Success criteria — Stage 1 passes only if all are directly observed:**

1. build succeeds
2. upload succeeds
3. the Python application starts
4. `Bridge.call("set_led_state", …)` reaches the STM32 callback
5. the onboard LED blinks approximately once per second
6. no Router / App Lab runtime errors

**Scope guard.** Do not expand Stage 1. Project export and on-disk discovery (UNVERIFIED item 12) is
a **separate observation**: if App Lab surfaces an Export or Save Project option naturally during the
Blink workflow, record it — otherwise leave it UNKNOWN and investigate after Stage 1. Runtime
validation must not be interrupted by searching menus.

**Stage 1 validates Python → Router → STM32 only. It does NOT validate:**

- STM32 → Python notifications
- `Bridge.notify()` semantics
- event throughput
- Windows application ↔ board Python communication (B5)
- Modulino hardware integration

Each of those is a separate stage. A green Stage 1 must not be read as a validated communication
layer.

**On success, proceed immediately to Stage 2** (MCU → Python event validation) — before attaching any
Modulino hardware and before writing any Seventh Sense-specific code. The communication layer is
fully validated before hardware integration begins.

### STAGE 1 RESULT — PASS, 2026-08-03

Blink LED run unmodified, no modules attached. All six pre-fixed criteria directly observed:
build succeeded, upload succeeded, app container started, LED blinked at ~1 s intervals, no Router /
App Lab / Python / upload / runtime / shutdown errors.

**`Python → RouterBridge → STM32 → physical LED` is VERIFIED.**

**Criterion 4 was proved causally, not by correlation.** A blinking LED alone would be effect
evidence only — a sketch-local blink loop looks identical. But pressing **Stop halted the blinking**.
Had the sketch been driving the LED itself, stopping the Python app would not have stopped it. The
Python side was therefore driving the LED through the Bridge.

Incidental findings:

| Finding | Consequence |
| --- | --- |
| Board Python is **3.13.14** | Differs from both host interpreters (3.11.0 / 3.12.10). Board-side code targets 3.13; do not carry host assumptions across |
| Serial Monitor blank — reference sketch emits no serial logs | Consistent with the earlier zero-byte COM5 reads. Explains that observation; still does **not** identify which processor owns COM5 |
| First-run build + upload + start ≈ **1 min 46 s** | Roughly a third of a five-minute demo slot. Hard rule: nothing is rebuilt on stage |
| After Stop, QRB-side blue LED stayed on | Linux side keeps running; only the app stops |

**Still unvalidated by Stage 1:** STM32 → Python notifications, `Bridge.notify()` semantics, event
throughput, B5, Modulino integration.

#### Baseline and recovery — VERIFIED 2026-08-03

```
commit  9a1ecde   baseline: add verified Blink RouterBridge reference from Stage 1
tag     unoq-routerbridge-baseline   (annotated object 8c06167 -> commit 9a1ecde)
sha256  7696A3B56D6BD0F71065FF380AE283D5500BA920E276156F19686D9AC6D2BC88
        (blink-routerbridge-baseline.zip — committed copy is byte-identical to the App Lab export)
```

Recovery was **exercised, not assumed**. Checked out the tag, imported the **committed** `.zip` into
App Lab, changed no source, and rebuilt: build succeeded, upload succeeded, the Python app started,
RouterBridge functioned, the STM32 red LED blinked at ~1 s, and Stop halted it. No build, upload,
runtime, Router or App Lab errors.

**The distinction that makes this meaningful:** recovery was performed *from the tagged repository
artifact*, not from the already-working App Lab project. A checkout alone would have proved only that
files can be restored — firmware persists on the STM32 and survives one. Rebuilding and re-uploading
from the archive proves recovery of **function**.

`baseline/` is now **read-only**. It is the rollback point. Do not modify it, do not delete the App
Lab Blink project, and do not develop Seventh Sense logic inside it. Stage 2 onward works on fresh
App Lab copies and separate repository paths.

### STAGE 2 RESULT — PASS, 2026-08-03

App `stage2-notify-test`, a fresh *Copy and edit app* from the Blink example. No Modulinos attached.
Sketch emitted `Bridge.notify("mcu_tick", counter)` once per second from `loop()` using a 32-bit
monotonic counter; Python registered `Bridge.provide("mcu_tick", …)` whose handler did nothing but
enqueue to a `queue.Queue`, with all validation and printing in the app loop.

All eight pre-fixed criteria met. Final output: `STAGE2_NOTIFY_PASS consecutive=60 gaps=0`. Blink
remained functional throughout, Stop halted cleanly, and no build, upload, Router, Python, App Lab,
runtime or shutdown errors occurred.

**`STM32 → Python` event delivery via `notify()` is VERIFIED.** Combined with Stage 1, both
directions are now individually proven.

#### Two API facts promoted from UNVERIFIED to VERIFIED

| Question | Answer |
| --- | --- |
| Can `Bridge.provide()` be called **before** `App.run()`? | **Yes.** Registration before `App.run()` works; no lazy-registration workaround is needed |
| Does plain Python `print()` surface in App Lab output? | **Yes**, with `flush=True`. Container stdout buffering otherwise risks making successful delivery look silent — always pass `flush=True` |

`Monitor.print()` was never needed and remains untested. Its documented prohibition inside
`provide()` handlers still stands and is untried.

#### What Stage 2 proves, and what it does not

**Proves:** delivery integrity. 60 consecutive values, each exactly `previous + 1`, so no silent
drops and no reordering at 1 Hz. The monotonic counter is what makes this stronger than "an event
arrived" — given that oversized `notify()` payloads fail *silently*, integrity is the property worth
testing.

**Also proves, incidentally:** the queue design is sound. Events continued to arrive and be buffered
while the app loop was blocked inside `Bridge.call()`, and none were lost. That validates the
callback-enqueues / loop-validates split for every later module.

**Does not prove:** throughput limits (1 Hz is far below any plausible ceiling), the 256-byte
boundary, coordinated round-trip behaviour (Stage 3), B5, or anything about Modulino hardware.

#### Stage 2 recovery — VERIFIED 2026-08-03

```
commit  28f14f3   firmware: add verified Stage 2 RouterBridge notify test
commit  598d18c   chore: protect vendored App Lab projects from line-ending normalisation
tag     unoq-stage2-notify -> 598d18c
sha256  80B70870112E01008FF04CA5C70A7DE308723D610E1B36158251FE4345173E53
        (stage2-notify-test.zip — committed copy byte-identical to the App Lab export)
```

Imported the **committed** archive, not the live App Lab project. Build, upload, startup, notify
delivery and blink all passed; 60 consecutive events, `STAGE2_NOTIFY_PASS consecutive=60 gaps=0`,
clean shutdown, no errors.

**The tag was created only after recovery passed** — a change of order from the baseline, which was
tagged first. A tag is a promise that a revision is recoverable; making it before the promise is
tested means publishing an unverified claim. Nothing was pushed, so had recovery failed the commit
could have been amended with no tag pointing at it. Use this order for every subsequent stage.

It points at `598d18c` rather than `28f14f3` because the artifact lands in the former but only the
latter has both the artifact *and* the preservation rules protecting it correct.

**`baseline/` and `firmware/arduino-unoq/apps/stage2-notify-test/` are now both frozen.** Stage 3
works on a fresh App Lab copy and a new repository path.

### STAGE 3 RESULT — PASS, 2026-08-04

Five attempts, two independent defects found and fixed in isolation, one variable changed per
attempt throughout. Full detail in `feedback/issue-log.md`, CC-027 and CC-028; summarized here.

| Attempt | Change under test | Result |
| --- | --- | --- |
| 1 | Two-argument `Bridge.notify("mcu_event", event_seq, last_ack)` / `def on_mcu_event(seq, last_ack)` | FAIL — `STALL last_seq=NONE`; no event ever reached Python |
| 2 | Packed single-argument `notify()`/`provide()`, isolating multi-argument delivery as a variable | FAIL — identical `STALL`; ruled out multi-argument packing as the sole cause |
| 3 | Boolean-gated readiness handshake, `start_roundtrip(uint32_t ignored)` | FAIL — `ValueError: Wrong type parameter in position: 0`, before the handler ever ran |
| 4 | `start_roundtrip(bool start)` / `Bridge.call("start_roundtrip", True)` | FAIL at `ack_event(uint32_t seq)` — same wire-type error, one call later; readiness handshake, gate, and packed transport all confirmed working up to that point |
| 5 | `ack_event(int32_t seq)` — signed parameter, per the `unpackable<T>()` overload rule sourced from `hideakitai/MsgPack` (CC-028) | **PASS** |

Final token:

```
STAGE3_ROUNDTRIP_PASS trips=30 gaps=0 ack_rpc_ms_min=5.0 mean=6.2 max=7.4
```

**Verified by attempt 5.** The Boolean readiness handshake (`start_roundtrip`) executes correctly
and gates the MCU's first emission — closing the attempt-1/2 stall. Packed single-argument
`mcu_event` delivery (seq and last_ack packed into one uint32_t, 16 bits each) works. `provide_safe()`
is proven for the first time in this project, by both `start_roundtrip` and `ack_event`. Sequence
continuity held from 0 through 30 with zero gaps, and every event after the anchor echoed the
previous acknowledged sequence — the acknowledgment gate itself is proven, not merely the plumbing
around it. Thirty complete causal closures passed. Acknowledgment RPC latency: 5.0 ms min, 6.2 ms
mean, 7.4 ms max — informational only, per the original Stage 3 criteria; not a full-system
round-trip figure.

**Export and reconciliation — DONE, 2026-08-04.** `stage3-roundtrip-test.zip` exported from App
Lab: sha256 `119bbb4f1f65a02b1ddedd605adb11a32aaea0092123de0209db49cf9fbd2197`, 167962 bytes,
modified 2026-08-04 13:50:14. Reconciled file-by-file against the working tree: `app.yaml`,
`sketch/sketch.yaml`, and `python/main.py` were already byte-identical. `sketch/sketch.ino` was
**not** — the exported file (what was actually built, uploaded, and run) is missing the two
explanatory comment blocks the working-tree draft carried for the `int32_t` fix and the
`start_roundtrip` rationale; the code itself — types, logic, structure — is identical. The working
tree has been overwritten to match the export exactly, since the export is the artifact that was
actually verified, not the annotated draft. `README.md` and `assets/docs_assets/` — inherited
unmodified from the Blink example, never edited for Stage 3 — were absent from the working tree
and have been added from the export. The `.zip` itself is vendored at
`firmware/arduino-unoq/apps/stage3-roundtrip-test.zip`, sha256-confirmed byte-identical to the
original download.

#### Stage 3 recovery — VERIFIED 2026-08-04

```
commit  762f06f   firmware: commit verified Stage 3 RouterBridge round-trip test
tag     unoq-stage3-roundtrip -> 762f06f
sha256  119BBB4F1F65A02B1DDEDD605ADB11A32AAEA0092123DE0209DB49CF9FBD2197
        (stage3-roundtrip-test.zip — committed copy byte-identical to the App Lab export)
```

Imported the **committed** archive, not the live App Lab project. Build, upload, startup, the
readiness handshake, and the full acknowledgment-gated round trip all passed: 30 causal closures,
zero gaps, `STAGE3_ROUNDTRIP_PASS trips=30 gaps=0 ack_rpc_ms_min=5.6 mean=6.5 max=8.2`, clean
shutdown, no errors.

**Confirms, from the committed archive rather than the live App Lab project — not merely
re-observed in the same session that originally passed:** `STAGE3_START_RPC_OK` (readiness
handshake), sequence continuity 0 through 30, every event echoing the preceding acknowledgment,
packed single-argument `mcu_event` delivery, both `provide_safe()` handlers (`start_roundtrip`,
`ack_event`), and the Python-`int` → C++ `int32_t` binding fix from CC-028.

**`firmware/arduino-unoq/apps/stage3-roundtrip-test/` is now frozen**, same as `baseline/` and
`stage2-notify-test/`. Stage 4 (B5) works on a fresh path.

**What Stage 3 does not prove.** Modulino hardware, B5 (Windows application ↔ board Python
transport), or throughput beyond the ~1 Hz gated rate exercised here.

### STAGE 4 (B5-A) RESULT — Board→Windows ingestion PASS, 2026-08-05

B5, the largest unknown flagged since Stage 1, is **partially** resolved: the board can reliably
reach the Windows host and post real sensor events into the existing backend. Windows→board
control (Pixels/Buzzer commands) is a separate, still-open piece — see BLOCKERS, B5 below.

**Transport investigated in sequence, one variable at a time:**

| Attempt | Transport | Result |
| --- | --- | --- |
| `adb reverse`, App Lab → `127.0.0.1:8899` | App Lab's own Python container connecting to the tunnel's expected endpoint | FAIL — `ConnectionRefusedError` (errno 111). Root-caused: App Lab's Python runs in a separate network namespace from the root/`adbd` namespace where `adb reverse` actually terminates the tunnel |
| `adb reverse` via the container's own gateway, `172.25.0.1:8899` | Same tunnel, reached via the discovered default gateway instead of `127.0.0.1` | Connects (TCP handshake succeeds) but **payload never arrives** — confirmed even after adding a correct `shutdown(SHUT_WR)` + ack-wait handshake. Root cause not established; abandoned rather than pursued further |
| Direct LAN, UNO Q Wi-Fi `192.168.1.254` → Windows Wi-Fi `192.168.1.81:8420` | Board and host on the same LAN, no `adb` involved at all | **PASS** — raw reachability, then real `POST /api/v1/signals/batch` ingestion (`status=200 body={"accepted":1}`), confirmed against actual backend request logs |

Full attempt-by-attempt detail in `feedback/issue-log.md`, CC-029 and CC-030.

**`adb reverse` is permanently abandoned as the transport. Direct LAN is production.**

**Production forwarding architecture, verified end-to-end:**

- Board-side Python builds a `LiveSignalEvent`-shaped dict per sensor event, reusing the existing
  backend schema (`apps/windows-control-surface/backend/app/schemas/events.py` — verified from
  source that `unit` is an unconstrained string and `source_mode` defaults to `simulated` if
  omitted, so it is always set explicitly to `live`).
- Events go onto a bounded, in-memory queue (`FORWARD_QUEUE_MAXSIZE = 200`, oldest evicted on full)
  from the main `loop()` thread — pure enqueue, no I/O, no blocking.
- A single daemon worker thread owns all HTTP activity: collects a batch
  (`FORWARD_BATCH_MAXSIZE = 25`, up to a `FORWARD_FLUSH_INTERVAL_S = 1.0` s collection window),
  then `POST`s it with bounded retry (`FORWARD_MAX_ATTEMPTS = 3`, backoff `0.5s`/`1.0s`,
  `FORWARD_REQUEST_TIMEOUT_S = 3.0`), retrying only `URLError`/408/429/5xx — never ordinary 4xx.
- Verified: all six event types (`button.helpful`, `button.not_helpful`, `knob.intensity`,
  `distance.mm`, `thermo.celsius`, `thermo.humidity`) accepted by the real backend in one
  controlled batch (`count=6`); separately confirmed the main loop never blocks during a sustained
  backend outage — console `EVENT ...` lines kept printing on schedule throughout.

**What this does not prove.** Windows→board commands (`pixels_state`/`buzzer_once`/`outputs_clear`)
— registered on the board (`Bridge.provide_safe`) but nothing on the Windows side calls them yet.
Canonical feature-name/unit alignment with the scoring pipeline — `feature_schema.v1.yaml` expects
e.g. `screen_distance_mean_cm` in centimetres and `knob_self_report` on a 0–10 scale; the board
currently sends `distance.mm` in millimetres and `knob.intensity` on 0–100, accepted by ingestion
but not yet meaningful to scoring. Production-safe deployment (hardcoded LAN IP, required
`0.0.0.0:8420` bind, firewall rule — CC-034). Graceful worker shutdown (CC-035). Knob reliability
across runs (CC-031, intermittent, root cause unconfirmed).

### Baseline discipline — preserve every known-good state

**As soon as Stage 1 passes, commit and tag it before touching anything else.**

```
git tag unoq-routerbridge-baseline
```

Commit the working example itself, not merely a note that it worked. Tag every subsequent stage
that passes.

The reason is competition risk, not tidiness: if integrating the Buttons module or the Windows
application breaks something close to the deadline, an unambiguous rollback point is the difference
between losing an hour and losing the submission. A baseline that exists only as a memory of "it
worked yesterday" is not a baseline.

**Agreed sequence — decided 2026-08-03. Documentation is deliberately NOT committed first.**

1. Run Stage 1 (Blink LED, unmodified) and confirm it executes.
2. Get the working project into the repository — target `baseline/blink-routerbridge/`. Use App
   Lab's **official Export**, which produces a standard `.zip`. Unpack it into the repo. Do not
   filesystem-hunt on the host: **the project lives on the board**, not on the PC.
3. Commit, then tag `unoq-routerbridge-baseline`.
4. **Exercise the recovery procedure once**, in full.
5. Only then commit the bring-up documentation and runbook.

The first tag must represent a **proven executable state**, not a documented architecture.

## RECOVERY RULE — a checkout is not a recovery test

`git checkout <tag>` restores *files*. It does not reflash the board. Firmware persists on the STM32
and survives a checkout, so a clean `git status` proves nothing about hardware.

**The recovery procedure is:**

```
checkout  →  build  →  upload  →  verify LED blinks
```

Anything less proves recovery of text, not recovery of function — and function is what will be
needed at 2 a.m. two days before submission. This applies to every tagged stage, not just the first.

## BASELINE INVARIANT — three states must correspond

**A baseline is valid only when all three of the following correspond to the same source revision:**

1. the **Git revision**
2. the **App Lab project**
3. the **firmware programmed onto the board**

These drift independently. Editing in App Lab without committing desynchronises 1 from 2. Committing
without uploading desynchronises 3 from both. Uploading from a dirty working tree produces firmware
that matches no revision at all — the worst case, because the board works and nothing on disk
explains why.

**Every baseline must synchronise all three.** Every tag operation therefore ends with an upload and
a verification, not with a commit. Treat a tag whose three states have not been reconciled as
untrusted, regardless of how recently it was created.

**Accepted risk in the meantime.** Until step 5, the bring-up documentation, issue log and runbook
exist only as uncommitted working-tree files. That is a deliberate trade for a meaningful first tag,
not an oversight.

### Shared RPC API — the protocol contract

Named RPC endpoints, **replacing** the original text protocol.

| Python → STM32 | STM32 → Python |
| --- | --- |
| `set_state()` | `button_pressed()` |
| `start_breathing()` | `knob_changed()` |
| `stop_breathing()` | `distance_updated()` |
| `buzz_once()` | `temperature_updated()` |
| `set_brightness()` | |

The STM32 remains a deterministic hardware controller and event shaper. **All AI reasoning stays on
the Python side.** The original `STATE:CALM` / `BUTTON:HELPFUL` text protocol is superseded — retained
in this document only as historical context, not as an implementation target.

---

## BLOCKERS

**B1 — RESOLVED 2026-08-03.** USB selective suspend disabled on AC (`0x00000001` → `0x00000000`,
verified by re-query, no elevation needed). Sleep and hibernate confirmed still `never` on AC. The
board software update was applied successfully and the board re-enumerated intact. **Residual:** the
DC/battery value is still `0x00000001` — set it before demo day if there is any chance of running
unplugged. Original context follows.

**B1 (original) — USB selective suspend is enabled ahead of a single-shot board software update.**
Gates the update itself. Sleep and hibernate are already `never` on AC, so those are safe. USB
selective suspend at `0x00000001` lets Windows suspend an idle USB device, and the pending
operation writes a Zephyr core, `adbd`, the router and the App Lab runtime to the board across that
connection. There is **one board and one demo machine, with no spare**. Disable it first, after
recording the original value:

```
powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0
powercfg /setactive SCHEME_CURRENT
```

Related: **no rollback or recovery procedure for an interrupted board update is documented**
(CC-020). The update is still the right move — it aligns the on-board stack with host App Lab
0.9.0 — but it must be treated as a release operation, not a routine click.

**B5 — PARTIALLY RESOLVED 2026-08-05.** Board→Windows ingestion is proven via direct LAN (see
STAGE 4 / B5-A result above) — the board reliably posts real sensor events into the existing
backend. Windows→board command dispatch (Pixels/Buzzer) is not yet built; that half of B5 remains
open. Original context, written before this was investigated, follows.

**B5 (original) — HIGHEST-PRIORITY BLOCKER after Stage 1. The Windows application's route to the board is
undesigned.**

This is the largest remaining uncertainty in the entire project, and it is no longer the Arduino
board. The end-to-end system is:

```
Windows AI application
        ?          <-- the only undesigned segment
Board Python (App Lab App)
        ↓  Bridge
      STM32
        ↓
    Hardware
```

Stages 1–3 validate **board-Python ↔ STM32** and nothing beyond it. **The hackathon deliverable is
not an App Lab demo — it is a Windows `.EXE` / `.MSIX` that interacts with the board.** A green
Stage 3 does not mean the product path works.

Two constraints already bear on the design:

- A community report describes `arduino.app_utils.Bridge is not available` when Python runs directly
  rather than through App Lab's containerised app launcher. If accurate, board-side Python must run
  **as an App Lab App**, not a standalone script.
- Containerised Python has no display server access, so GUI frameworks do not run on the board. The
  dashboard belongs on Windows regardless.

**Major progress 2026-08-03 — official documentation, `arduino/docs-content`,
`content/software/app-lab/7.cli/1.cli/apps-lab-cli.md`:**

`arduino-app-cli` is the command-line engine behind App Lab. It is **pre-installed on the UNO Q and
runs on the board**. **A host computer can drive it remotely over ADB via USB, or over SSH on the
local network.** Documented commands include `app new`, `app start`, `app stop`, `app logs`,
`app list`, `system update`, `system set-name`, `system network enable|disable`, `system cleanup`,
`brick list`, `brick details`.

**What this settles:** a host-driven control path to the board exists and is officially supported.
ADB-over-USB is no longer a guess.

**What it does NOT settle — read carefully.** `arduino-app-cli` is **application lifecycle
management** — start, stop, list, logs. It is **not** a runtime data channel. Seventh Sense needs the
Windows application to exchange state and events with the board-side Python app *while both are
running*, and nothing above provides that.

**Remaining design question:** the runtime data path. Leading candidate is the board-side Python app
opening a socket, reached from Windows via `adb forward` — consistent with the `adb` process already
observed listening on `127.0.0.1:8800`. **Still a hypothesis.** SSH-over-LAN is a documented
alternative but adds a network dependency at a venue, which is a reliability cost on demo day.

**Superseded 2026-08-05.** The `adb forward`/`reverse` hypothesis was tested directly and failed —
see STAGE 4 (B5-A) RESULT above and CC-029. Direct LAN (the "network dependency at a venue" this
paragraph flagged as a cost) is what actually works, and is now the production transport for
board→Windows ingestion. This paragraph is left for historical context; do not re-attempt
`adb reverse`/`forward` for this purpose.

**B2a — Reverse direction (MCU → Linux) is unproven and unexercised by the chosen reference.**
The canonical RouterBridge reference is App Lab's **Blink LED** example (there is no example named
for RouterBridge — see CC-023). It demonstrates Python `Bridge.call("set_led_state", ...)` reaching
sketch `Bridge.provide("set_led_state", ...)` — i.e. **host → MCU only**.

Our protocol needs both directions. `STATE:`, `BREATHING:`, `FOCUS:` and `BUZZER:` are host → MCU
and are covered. But **`BUTTON:HELPFUL`, `BUTTON:NOT_HELPFUL`, `KNOB:INTENSITY:`, `DISTANCE:` and
`THERMO:` are all MCU → host**, which Blink LED does not demonstrate. That direction requires the
sketch to originate `Bridge.call()` or `Bridge.notify()` against a handler registered on the Python
side.

It is also the direction carrying the documented deadlock hazard: "Calling `Bridge.call` from within
an RPC callback may cause an MCU–CPU IPC deadlock." Button handling is exactly that shape.
**Plan a second minimal test for the reverse direction before Phase 11 (buttons).** Use `notify()`
or queue from the main loop; never nest a blocking `call()` inside a callback.

**B2 — Host-to-board transport: host leg RESOLVED, MCU leg unproven.**
The host reaches the board over **ADB** — observed directly (see VERIFIED). The remaining unknown is
the Linux-to-MCU leg and the end-to-end round trip. **Do not implement the `STATE:` / `BUTTON:`
protocol over plain serial**; that model is now positively contradicted for the sanctioned path.
Resolve by running the official RouterBridge example unmodified and confirming a
Python ↔ Router ↔ STM32 round trip before writing project code.

**B4 — Two `adb` binaries on the host, different versions (CC-021).**
Demo-day hazard. App Lab's `adb` (32.0.0, under `Arduino15\packages`) currently owns the ADB server
on port 5037. A second copy exists under `%LOCALAPPDATA%\Android\Sdk\platform-tools`. ADB allows one
server per host, and a version-mismatched client **kills the running server and starts its own** —
which would drop App Lab's board connection and present as flaky hardware.
**Rule: never invoke a bare `adb`. Always use App Lab's binary by full path.** Do not add either to
`PATH`. If the board disconnects for no apparent reason, suspect an ADB server restart before
suspecting the hardware.

**B3 — RESOLVED 2026-08-03.** All six Arduino Modulino modules confirmed present, one each. Qwiic
I2C, no pin wiring. Verified API recorded in VERIFIED above. Remaining minor unknown: how many Qwiic
connectors the UNO Q exposes, and therefore the chain topology — confirm visually, do not assume.

**Known trap, not yet a blocker — two Python interpreters.** `python` is 3.11.0 but `py` is
3.12.10, and `pip` is bound to 3.11.0. Installing `pyserial` with one and running with the other
yields `ModuleNotFoundError` exactly where a serial fault is the expected explanation. Pin one
interpreter and use a virtual environment for all PC-side device tooling.

---

## PROTOCOL SPEC (as designed — subject to B2)

PC to Arduino:
`STATE:CALM`, `STATE:LOAD_RISING`, `STATE:OVERLOAD`, `BREATHING:START`, `BREATHING:STOP`,
`FOCUS:START`, `FOCUS:STOP`, `BUZZER:ONCE`

Arduino to PC:
`BUTTON:HELPFUL`, `BUTTON:NOT_HELPFUL`, `KNOB:INTENSITY:<0-100>`, `DISTANCE:<value>`,
`THERMO:<value>`, `BUZZER:ACK`

States: CALM green · LOAD_RISING yellow · OVERLOAD red · BREATHING blue pulsing ·
FOCUS purple or soft white · IDLE off or dim

This transport is **unverified**. Do not build on it until B2 is resolved.

---

## WORKING AGREEMENT — FOLLOW THIS EXACTLY

Work in phases, one at a time. At the end of every phase:

1. Summarise what was checked.
2. State **PASS / FAIL / BLOCKED**.
3. Explain what the result means.
4. Give **the next single step only**.
5. **Stop and ask for confirmation.** Never continue automatically.

A phase is complete **only** when observed PowerShell output or observed device behaviour proves
it. Operator assertion is not proof of a technical claim.

If a phase fails: do not improvise. Mark it **BLOCKED**, state exactly what evidence is missing,
and give the single safest next diagnostic step.

A module is not ready until: base board detected, communication path confirmed, firmware/tooling
path confirmed, wiring documented, module behaviour tested, PC integration tested, and a
mock/fallback mode exists.

## PROHIBITIONS

- Do not hallucinate hardware behaviour.
- Do not invent UNO Q pinouts.
- Do not invent firmware upload commands unless verified.
- Do not use COM4. Use COM5 only.
- Do not upload firmware until the tooling path is confirmed.
- Do not attach modules until base board validation is complete.
- Do not install `arduino-cli` — wrong tool for this board.
- Do not install a standalone `adb` unless the official workflow proves it necessary; a second
  transport contending for the same interface is risk without demonstrated benefit.
- Do not require a diffuser or any smart-home device.
- Do not make medical claims.
- Do not build employee-monitoring behaviour.
- Do not store raw personal data.
- Do not commit secrets, internal confidential documents, unsanitised logs containing machine
  identifiers, or unnecessary large binaries.

## SANITISATION

The repo is public at submission. Before committing anything, strip usernames and home paths
(`<user>`, `%TEMP%`), board and device serial numbers, PnP instance path suffixes (keep
`VID_xxxx&PID_xxxx`, drop the rest), hardware UIDs, machine names, MAC/IP addresses. The board
serial and instance suffixes observed during bring-up must not be committed.

## SUBMISSION REQUIREMENTS (context for prioritisation)

Scored on: technical implementation (resource use, latency, energy efficiency); use case and
innovation; deployment and accessibility (easy install); presentation and documentation.
Must ship: open-source code, README, setup and run instructions, dependencies, licence, team
details, and a Windows `.EXE` or `.MSIX`. Majority of the system must run locally or on edge.
Tests, references, and well-commented code are expected.

Note for scoring: **B1 directly damages the deployment and accessibility criterion**, because
setup instructions currently cannot say "run one command" — they must say "open a browser and
click a button". Version pinning via recorded SHA-256 is the available mitigation.

## OPEN DELIVERABLES

- `runbook/demo-day-runbook.md` — operational checklist for the event. Every item traces to an
  issue ID. **Keep it current as new findings land.** The highest-risk item on it: the laptop is
  currently powered through the USB-C monitor cable, and there will be no monitor at the venue.
- `feedback/issue-log.md` — 22 entries, `CC-001` … `CC-022`, is the post-event feedback artefact.
  Keep it current. Add entries as friction is encountered; mark wrong entries `Withdrawn` in place
  rather than deleting them.
- Phase 15 targets: `firmware/arduino-unoq/src/serial_test/pc_serial_test.py`, plus updates to
  `shared/protocol/serial-commands.md`, `firmware/arduino-unoq/README.md`,
  `docs/device-integration.md`, `docs/device-fallback-plan.md`.
- Phase 16: mock adapter so the dashboard can show `Arduino: simulated mode`. A fallback that has
  never been executed is not a fallback — it must be exercised.

## IMMEDIATE NEXT ACTIONS

1. **Clear B1 first:** record the current USB selective suspend value, then disable it. Confirm
   the board is on a direct laptop USB-C port and the host is on AC.
2. **Apply the App Lab board software update.** Do not interrupt it. Do not touch the cable.
3. **Verify the board re-enumerates** afterwards: `VID_2341&PID_0078` with its three interfaces,
   and a COM port present. The port number **may change** — re-derive it, do not assume COM5.
4. **Re-record the on-board component versions** and diff against the pre-update set above.
5. **Stage 1 — run the Blink LED example unmodified.** It is the canonical RouterBridge reference
   (CC-023). A failure on Arduino's own example is a platform problem; a failure in our first sketch
   would be ambiguous. Capture build result, upload output, Python startup, LED behaviour, any
   Router warnings, and **build + upload duration**.
6. **Commit and tag the baseline immediately** — `unoq-routerbridge-baseline`. Before anything else.
7. **Confirm the official Bridge API Reference in a browser** and promote or correct the `notify()`
   working design. The page renders client-side and cannot be fetched programmatically.
8. **Then attack B5** — the Windows-to-board transport. Highest-priority unknown once Blink passes.
9. **Commit** the uncommitted `feedback/`, `handoff/` and `runbook/` files. Do not push without
   asking. Never commit the board password (CC-019).

## REFERENCES

- UNO Q product page — https://www.arduino.cc/product-uno-q/
- App Lab documentation — https://docs.arduino.cc/software/app-lab/
- App Lab Windows setup — https://docs.arduino.cc/software/app-lab/setup/windows/
- Router RPC tutorial (organiser-supplied) — https://docs.arduino.cc/tutorials/uno-q/routerbridge-multilanguage/
- UNO Q user manual — https://docs.arduino.cc/tutorials/uno-q/user-manual/
- `arduino/arduino-router` — https://github.com/arduino/arduino-router
- `Arduino_RouterBridge` — https://github.com/bcmi-labs/Arduino_RouterBridge
- App Lab 0.3.2 release, Windows arm64 — https://forum.arduino.cc/t/app-lab-0-3-2-is-here/1421084
- Windows ARM PC blocker thread — https://forum.arduino.cc/t/unable-to-run-app-lab-on-windows-arm-pc/1411555

**Note:** `docs.arduino.cc` pages render client-side and return blank to automated fetches.
`raw.githubusercontent.com` copies of the library and service READMEs **are** readable — use those
when you need machine-readable vendor documentation.
