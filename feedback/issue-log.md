# Issue Log

Project: Cognitive Clone / Seventh Sense
Workstream: Arduino UNO Q hardware bring-up
Branch: `feature/arduino-rb3-device-integration`
Log opened: 2026-08-03

## Target environment

The development host and the demo host are the same machine. This was confirmed on 2026-08-03
and it removes an entire class of porting risk: every result recorded below is a result on the
final target, not on a stand-in.

| Item | Value |
| --- | --- |
| Host | Dell Latitude 7455, ARM64-based PC |
| SoC | Snapdragon X Elite X1E80100, Qualcomm Oryon, 12 cores / 12 threads, 3.42 GHz |
| Memory | 32 GB |
| OS | Windows 11 Pro, build 26100, ARM 64-bit |
| Shell | Windows PowerShell 5.1 (ARM64) |
| Board | Arduino UNO Q — Qualcomm Dragonwing QRB2210 (Linux) + STM32U585 (MCU) |
| Board USB ID | `VID_2341&PID_0078`, composite: ADB interface + USB CDC serial |
| Serial port | COM5 |

A second machine appears in early entries: a Surface-class Windows-on-Snapdragon X Elite laptop
used before the official unit was available. Entries CC-005 and CC-006 originate there and do
**not** describe the target host. See CC-007.

## Register

| ID | Severity | Area | Summary | Status |
| --- | --- | --- | --- | --- |
| CC-001 | S3 | Repository | Documented working branch did not exist | Resolved |
| CC-002 | S4 | Repository | Remote-tracking refs pointed at deleted branches | Resolved |
| CC-003 | S2 | Process | Bring-up plan captured USB baseline after device insertion | Resolved |
| CC-004 | S2 | Process | Shell state does not survive between automated steps | Resolved |
| CC-005 | S2 | Host (prior) | COM4 could not be attributed to any device | Closed - not reproducible |
| CC-006 | S2 | Host (prior) | USB-C insufficient-power warning on board insertion | Closed - not reproducible |
| CC-007 | S3 | Process | Host swapped mid-bring-up; inferences crossed hosts | Resolved |
| CC-008 | S2 | Vendor tooling | App Lab is not published to winget | Open |
| CC-009 | S2 | Vendor release eng. | No verifiable direct installer URL; releases carry no assets | Open |
| CC-010 | S3 | Vendor docs | Documentation pages render client-side only | Open |
| CC-011 | S4 | Vendor docs | Help Center returns HTTP 403 to non-browser clients | Open |
| CC-012 | S2 | Vendor tooling | Windows ARM64 unsupported at launch, under-documented | Resolved by vendor |
| CC-013 | S2 | Vendor tooling | Package search steers users to the wrong toolchain | Open |
| CC-014 | S3 | Host | Two Python interpreters on PATH at different versions | Open |
| CC-015 | S4 | Host | Unidentified USB HID device in host baseline | Monitoring |
| CC-016 | S4 | Vendor tooling | `adb` absent from host; transport ownership unconfirmed | Monitoring |
| CC-017 | S2 | Vendor docs | External-host participation in Router/Bridge undocumented | Open |
| CC-018 | S2 | Host | USB selective suspend enabled ahead of single-shot board update | Open |
| CC-019 | S3 | Process | Board provisioning creates credentials that must never be committed | Open |
| CC-020 | S2 | Vendor docs | No documented rollback or recovery for board software update | Open |
| CC-021 | S2 | Host | Two `adb` binaries at different versions can kill App Lab's connection | Open |
| CC-022 | S3 | Vendor docs | Modulino default I2C addresses and current draw not published | Open |
| CC-023 | S3 | Vendor docs | No example named for RouterBridge; reference is inside Blink LED | Open |
| CC-024 | S2 | Vendor docs | Python Bridge constraints found only via forum, not documentation | Open |
| CC-025 | S2 | Platform design | App Lab project source lives on the board, not the host | Open |
| CC-026 | S2 | Vendor example | Official Blink example contradicts documented `provide_safe()` guidance | Open |
| CC-027 | S3 | Firmware / Protocol validation | Stage 3 attempt 1 stalled before first `mcu_event`; multi-arg messaging suspected | Open |
| CC-028 | S2 | Firmware / RouterBridge type marshalling | `uint32_t` callback parameter rejects a plain Python `int`; fixed via `int32_t` | Resolved |
| CC-029 | S2 | Firmware / integration transport | `adb reverse` abandoned: App Lab container can't reach the tunnel; gateway path connects but drops payload | Resolved (abandoned) |
| CC-030 | S2 | Firmware / integration transport | Direct LAN established as production board→Windows transport | Resolved |
| CC-031 | S3 | Firmware / Modulino Knob | Knob proven functional but intermittent across runs; root cause unconfirmed | Open |
| CC-032 | S2 | Firmware/backend integration | Arduino signal names/units accepted by ingestion but not aligned to canonical scoring features | Open |
| CC-033 | S2 | Firmware/backend integration | Windows→board command transport (Pixels/Buzzer) not yet integrated | Open |
| CC-034 | S2 | Firmware/backend integration / deployment | Current transport config not production-safe (bind address, firewall, hardcoded IP) | Open |
| CC-035 | S3 | Firmware/backend integration | Daemon forwarding worker has no verified graceful shutdown hook | Open |

---

## CC-001 — Documented working branch did not exist

Severity S3. Area: Repository. Status: Resolved 2026-08-03.

**Observed.** `git branch --show-current` returned `main`. `git ls-remote --heads origin`
returned a single ref, `refs/heads/main`. The branch named in the project plan,
`feature/arduino-rb3-device-integration`, existed neither locally nor on the remote.

**Impact.** Minor, but caught only because branch state was verified before hardware work rather
than assumed. Had it gone unnoticed, bring-up commits would have landed on `main`.

**Action.** Created the branch from `main` at the scaffold commit. No upstream set; nothing
pushed until there is a commit worth pushing.

**Note for other teams.** Verify branch and remote before touching hardware. It costs one
command and it is the cheapest check in the whole sequence.

---

## CC-002 — Remote-tracking refs pointed at deleted branches

Severity S4. Area: Repository. Status: Resolved 2026-08-03.

**Observed.** `git branch -a` listed `origin/develop`, `origin/feature/repo-bootstrap` and
`origin/master`. `git ls-remote --heads origin` listed only `main`. The three refs were local
remnants of branches already deleted upstream.

**Impact.** None yet. Left in place they mislead anyone branching from or diffing against a ref
that no longer exists.

**Action.** `git fetch --prune`. All three pruned.

---

## CC-003 — Bring-up plan captured USB baseline after device insertion

Severity S2. Area: Process. Status: Resolved 2026-08-03.

**Observed.** The written plan ordered device connection and power validation ahead of the
"device absent" USB enumeration baseline.

**Impact.** Following the order as written would have placed the board in the *before* snapshot.
The subsequent `Compare-Object` would then have reported no new device, which reads identically
to a detection failure. Given that port attribution was already in doubt (CC-005), this would
very likely have been misread as a dead board and sent the investigation the wrong way.

**Action.** Resequenced to: inventory, baseline with board absent, then insertion and diff. The
checks themselves were not modified, only their order. Power-warning observation was folded into
the insertion step, since inserting the board is the power test.

**Note for other teams.** A differential measurement is only worth as much as its baseline. If
the plan lets the device under test contaminate the control, the plan is wrong regardless of how
carefully each individual step is executed.

---

## CC-004 — Shell state does not survive between automated steps

Severity S2. Area: Process / tooling. Status: Resolved 2026-08-03.

**Observed.** The plan held the baseline in a PowerShell variable (`$beforeArduino`) and diffed
against it in a later step. Under automation each step runs in a fresh shell. The working
directory persists; variables and functions do not. The variable was empty by the time the diff
ran.

**Impact.** The comparison would have diffed against nothing and reported every present device as
new — a false pass, which is worse than a false fail because nobody investigates it.

**Action.** Baseline persisted to `%TEMP%\unoq-usb-baseline.csv` and
`%TEMP%\unoq-serial-baseline.txt`, then re-imported for the comparison. `%TEMP%` deliberately,
not the repository, because the snapshot contains host-specific instance paths.

**Follow-up.** A second consequence, not yet exercised: the same constraint applies to any
long-lived serial session. Phase 8 onward must not assume an open port survives between steps.

---

## CC-005 — COM4 could not be attributed to any device

Severity S2. Area: Host (previous machine). Status: Closed - not reproducible.

**Observed.** On the Surface-class Snapdragon host, Windows presented COM4. COM4 remained
enumerated with the UNO Q physically disconnected.

**Impact.** Blocked the bring-up outright for a period. A COM port that persists across
disconnection cannot be attributed to the board, and opening an unattributed port risks writing
protocol traffic into an unrelated device.

**Resolution.** Not reproducible on the target host. On the Dell Latitude 7455 the serial
baseline with the board disconnected is empty: `[System.IO.Ports.SerialPort]::getportnames()`
returned no ports and `HKLM\HARDWARE\DEVICEMAP\SERIALCOMM` did not exist. COM4 has no presence on
the target machine and the ambiguity is void.

**Root cause.** Not determined, and deliberately not guessed. An early hypothesis attributing
COM4 to the security key was formed while evidence from two different hosts was being treated as
one dataset; it was withdrawn once the host change came to light (CC-007). The correct record is
that the cause was never established and no longer affects delivery.

**What actually unblocked it.** Not a diagnosis of COM4 but an empty baseline. With zero ports
enumerated before insertion, the single port appearing after insertion is attributable by
elimination. Proving what a port *is* turned out to be unnecessary once we could prove what was
*not there beforehand*.

---

## CC-006 — USB-C insufficient-power warning on board insertion

Severity S2. Area: Host (previous machine). Status: Closed - not reproducible.

**Observed.** On the Surface-class host, connecting the UNO Q raised a Windows notification
stating the PC might not supply the power the device requires. Board power LEDs were lit, so the
board was drawing current; USB enumeration did not complete.

**Impact.** Ambiguous failure. Microsoft's guidance lists several distinct causes — inadequate
cable, host on battery, connection through a hub or dock, device needing external power — and the
notification does not distinguish between them.

**Resolution.** Not reproducible on the target host. With the board connected directly to a
laptop USB-C port, no warning appeared and all three USB interfaces enumerated with `Status = OK`.

**Ruled out on the target host by measurement.** `Win32_Battery.BatteryStatus = 2` (AC power) at
97% charge, so "host on limited power" does not apply. Power reaches this host through a USB-C
monitor connection rather than a dedicated charger, and Windows still reports AC.

**Not established.** Whether hub topology caused the warning on the previous host. That host is
out of scope and the claim is unproven. Recorded because the target host does present a
multi-tier hub tree from the monitor (six `VID_0424` hub-class devices in the baseline), so the
topology risk is real here even though the symptom has not appeared.

**Standing instruction.** Connect the UNO Q directly to a laptop port on demo day. Not behind the
monitor, a dock or a hub. This follows Microsoft's own guidance and costs nothing to obey.

---

## CC-007 — Host swapped mid-bring-up; inferences crossed hosts

Severity S3. Area: Process. Status: Resolved 2026-08-03.

**Observed.** Bring-up began on a Surface-class Snapdragon X Elite laptop and continued on the
Dell Latitude 7455 once the official unit was available. Both are Snapdragon X Elite, which made
the substitution easy to overlook. For a period, observations from the two hosts were being
reasoned about as a single dataset.

**Impact.** One incorrect inference was formed and had to be withdrawn (see CC-005). No wasted
hardware work, but the reasoning error would have propagated into documentation had the host
change not been raised.

**Action.** Host identity is now recorded with each entry. Entries CC-005 and CC-006 are marked
as prior-host. The environment table at the top of this log states the target host explicitly.

**Note for other teams.** Two machines with the same SoC are not the same machine. Enumeration
state, COM assignments and USB topology are per-host. Record which host produced which
observation, and re-baseline after any host change rather than carrying findings across.

---

## CC-008 — App Lab is not published to winget

Severity S2. Area: Vendor tooling. Status: Open.

**Observed.**

```
winget search "App Lab"   ->  No package found matching input criteria.
winget search --name Arduino
    Arduino CLI          ArduinoSA.CLI          1.5.1
    Arduino IDE          ArduinoSA.IDE.stable   2.3.8
    Arduino IDE Beta     ArduinoSA.IDE.beta     2.0.0.0
    Arduino IDE RC       ArduinoSA.IDE.rc       2.0.0-rc9.3
    (plus Microsoft Store entries for Arduino IDE)
```

Arduino publishes the CLI and the IDE to winget. App Lab, which is the tool the UNO Q actually
requires, is absent.

**Impact.** No unattended or scriptable install path on Windows. Environment setup cannot be
automated, which works directly against the hackathon's Deployment and Accessibility criterion:
our setup instructions must tell a judge to open a browser and click a button rather than run one
command.

**Recommendation to vendor.** Publish App Lab to winget with an ARM64-capable installer. The
adjacent products are already there, so the distribution channel exists.

---

## CC-009 — No verifiable direct installer URL; releases carry no assets

Severity S2. Area: Vendor release engineering. Status: Open.

**Observed.** Four independent attempts to obtain an authoritative installer URL:

| Source | Result |
| --- | --- |
| `api.github.com/repos/arduino/arduino-app-lab/releases` | All seven releases (0.3.2 through 0.9.0) return `"assets":[]` |
| `arduino/arduino-app-lab` README | Build-from-source instructions only (`wails build`); no download links |
| `support.arduino.cc` manual-update article | HTTP 403 to non-browser clients (CC-011) |
| `arduino.cc/en/software` | Version 0.9.0 confirmed; download target injected client-side, no URL in markup (CC-010) |

**Impact.** The installer is only reachable through an interactive browser session. Consequences,
in order of importance:

1. Installation cannot be scripted, verified, or pinned to a version in setup documentation.
2. A pinned, reproducible environment is not achievable. "Download the current version" is not a
   reproducible instruction, and it will not stay true.
3. Automated release checks cannot confirm the correct architecture before execution.

**Action taken.** Declined to construct a plausible-looking `downloads.arduino.cc` URL and fetch
from it. An unverified binary obtained from a guessed path is not something to execute on the
machine that has to run the final demo. Install proceeds interactively, with artefact
verification performed after download and before execution — architecture, Authenticode
signature, publisher, SHA-256 recorded.

**Recommendation to vendor.** Attach built installers to GitHub releases, or publish a stable
versioned download URL and a checksum manifest. Source-only releases for a GPL-3.0 desktop
application with no binary assets and no documented download endpoint leaves downstream
integrators with no verifiable acquisition path.

---

## CC-010 — Documentation pages render client-side only

Severity S3. Area: Vendor documentation. Status: Open.

**Observed.** `docs.arduino.cc/software/app-lab/setup/windows/` and
`docs.arduino.cc/tutorials/uno-q/user-manual/` both return markup with no article content. The
text is injected after page load.

**Impact.** Official setup and hardware documentation is not machine-readable. Verifying
procedures programmatically is impossible, so setup steps must be transcribed by hand from a
browser — which is exactly the transcription step that introduces errors into bring-up
documentation.

Working around it cost real time here: the UNO Q architecture, the App Lab workflow and the
Windows ARM64 support timeline were all established from forum posts, a release announcement and
the product page instead of from the setup and user-manual pages, which are the correct sources
and were unreadable.

**Recommendation to vendor.** Server-render documentation content, or publish the underlying
Markdown. The content is already open in `arduino/docs-content`.

---

## CC-011 — Help Center returns HTTP 403 to non-browser clients

Severity S4. Area: Vendor documentation. Status: Open.

**Observed.** `support.arduino.cc/hc/en-us/articles/24305472458652-Manually-update-Arduino-App-Lab`
returns HTTP 403 Forbidden to a non-browser request.

**Impact.** Compounds CC-009. The one article that most plausibly carries manual download
instructions is unreachable to automation.

---

## CC-012 — Windows ARM64 unsupported at launch and under-documented

Severity S2 (historical). Area: Vendor tooling. Status: Resolved by vendor.

**Observed.** App Lab shipped AMD64-only for Windows. A user on a Qualcomm X Elite Windows ARM
machine — the same platform class as this project's target host — was unable to install it, and
asked that the documentation state the limitation, which at the time it did not.

**Vendor resolution.** A native Windows ARM build was released as 0.2.4 on 2025-11-25. Release
0.3.2 lists "Windows for arm64 architecture support (PC hosted mode)" as a feature. Current
version is 0.9.0.

**Why this is logged despite being fixed.** This project's exact hardware configuration was the
blocked case, and the block was silent — discoverable only by attempting the install or by
finding a forum thread. Published system requirements still read as "Windows 10 or later
(64-bit)", which does not distinguish AMD64 from ARM64. That phrasing was insufficient when the
gap existed, and it remains ambiguous now.

**Recommendation to vendor.** State supported architectures explicitly in system requirements,
and offer an explicitly labelled ARM64 download rather than a single generic Windows button.

**Action for this project.** Confirm the installed build is ARM64-native and not x64 under
emulation before accepting the tooling phase as passed. On Snapdragon an x64 build will often run
under emulation, so a working application is not by itself evidence of a native install.

**Closed out 2026-08-03.** App Lab 0.9.0 was installed interactively and launches correctly. The
native-versus-emulated question was then settled by measurement rather than by observing that the
application works. PE header of `C:\Program Files\Arduino\Arduino App Lab\Arduino App Lab.exe`
reports machine type `0xAA64`, i.e. **ARM64 native**. Recorded because "it launches" is not
evidence either way: an `0x8664` build would launch under emulation and behave identically to the
operator while costing latency and power. Any team validating an ARM64 install should read the PE
machine field or check the Architecture column in Task Manager's Details view.

---

## CC-013 — Package search steers users to the wrong toolchain

Severity S2. Area: Vendor tooling / discoverability. Status: Open.

**Observed.** Searching Windows package sources for Arduino tooling returns Arduino CLI and
Arduino IDE, and does not return App Lab (CC-008). The UNO Q is a QRB2210 Linux processor paired
with an STM32U585 microcontroller, and its documented workflow is App Lab, where a single "App"
combines Python on the Linux side with a C sketch on the microcontroller.

**Impact.** The obvious action — `winget install ArduinoSA.CLI` — installs a toolchain that does
not address this board, and does so convincingly enough that time is spent before the mismatch
becomes apparent. Avoided here only because the plan required confirming the UNO Q workflow
before installing anything.

**Recommendation to vendor.** Publish App Lab to the same package sources, and state on the UNO Q
product and documentation pages that App Lab is the required tool and that the classic IDE and
CLI path does not apply.

---

## CC-014 — Two Python interpreters on PATH at different versions

Severity S3. Area: Host configuration. Status: Open.

**Observed.**

```
python  -> Python 3.11.0   (%LOCALAPPDATA%\Programs\Python\Python311\python.exe)
py      -> Python 3.12.10  (Python launcher)
python3 -> Windows Store app execution alias
pip     -> bound to the 3.11.0 installation
```

**Impact.** Installing `pyserial` with one interpreter and running the serial test with another
produces `ModuleNotFoundError` at the point where a serial fault is the expected explanation. On
demo day that is a misdiagnosis waiting to happen. The Store alias for `python3` is a third
failure mode: it can trigger a Store prompt instead of running an interpreter.

**Mitigation.** Pin one interpreter for all device tooling and create a virtual environment for
the PC-side serial scripts. Invoke it by explicit path in run instructions. Do not rely on
`python` resolving as intended on a judge's machine or on ours.

---

## CC-015 — Unidentified USB HID device in host baseline

Severity S4. Area: Host configuration. Status: Monitoring.

**Observed.** The device-absent baseline contains `VID_045E&PID_00CB`, class HIDClass, a
Microsoft-vendor USB input device, on the monitor's hub tree. The operator reported no
peripherals connected.

**Impact.** None. It is present in the baseline, so the differential comparison excludes it.
Logged because an unexplained device in a control measurement should be named rather than
ignored, and because six `VID_0424` hub-class devices in the same baseline confirm the monitor
presents a multi-tier hub tree (relevant to CC-006).

---

## CC-016 — `adb` absent from host; transport ownership unconfirmed

Severity S4. Area: Vendor tooling. Status: Monitoring.

**Observed.** The UNO Q enumerates an `ADB Interface` alongside its USB CDC serial interface.
No `adb` executable is present on the host PATH.

**Impact.** None yet. App Lab is expected to supply its own device transport. Recorded so that,
if the upload path later turns out to require a system `adb`, the dependency is documented rather
than discovered during the demo.

**Constraint.** No standalone `adb` will be installed unless the official workflow proves to
require it. Adding a second transport that can contend for the same interface is a risk with no
demonstrated benefit.

---

## CC-017 — External-host participation in Router/Bridge undocumented

Severity S2. Area: Vendor documentation / architecture. Status: Open.
Raised 2026-08-03 after reviewing the RouterBridge reference supplied by the hackathon organisers.

**Context.** The UNO Q communication model is now established from primary sources:

- `arduino-router` is a Linux-side daemon on the QRB2210, described as "a MessagePack RPC Router
  that allows RPC calls between multiple MessagePack RPC clients, connected together in a star
  topology network, where the Router is the central node". It exposes a `msgpackrpc` Python
  client package, and takes a `-p PORT` flag to attach to the MCU over a serial port.
- `Arduino_RouterBridge` is the sketch-side library. It provides a `Bridge` singleton with
  `Bridge.begin()`, `Bridge.provide()` / `Bridge.provide_safe()` to serve RPCs, and
  `Bridge.call()` / `Bridge.notify()` to invoke them.
- Bridge transport, per the library README: the `Bridge` object "is defined over an UART port
  routed by the zephyr core, falling back to Serial1 if the core does not provide it".

**The gap.** Every documented path is *on-board*: Linux process to MCU, or Linux process to Linux
process, over a local star topology. Nothing in the router README, the library README or the
tutorial states whether an **external host** — in our case a Windows PC over USB — can join the
star, and if so by what mechanism. Candidates are adb port forwarding, TCP over the network, or
the USB CDC serial interface, and the documentation distinguishes none of them. The router README
in particular does not state its client transport at all: no Unix socket path, no TCP port.

**Impact.** This is the last unresolved question in our device architecture, and it determines
where our PC-to-board protocol terminates. Our protocol was specified as PC-to-Arduino over
serial. That assumption now looks unsafe, for a concrete reason: the MCU's Bridge runs over an
internal UART to the QRB2210, not over USB, so the enumerated USB CDC port is more likely
presented by the Linux side than by the microcontroller. If that is so, "PC writes `STATE:CALM`
to COM5 and the sketch reads it" does not describe this board.

**Stated as hypothesis, not finding.** The board enumerates one composite USB device exposing an
ADB interface and a USB CDC serial interface. A Linux SoC in USB gadget mode exposing ADB plus a
console is consistent with what we observe, but we have not proved which processor terminates
COM5. No design decision will be taken on this until it is tested.

**Test performed 2026-08-03 — inconclusive.** Two passive reads of COM5 at 115200 baud with
`DTR = false` and `RTS = false`, nothing written in either case:

| Test | Procedure | Result |
| --- | --- | --- |
| 1 | Open COM5, capture | `Captured bytes: 0` |
| 2 | Disconnect, wait for COM5 to vanish, reconnect, open, capture 20 s of startup output | `Captured bytes: 0` |

Silence does not identify the endpoint. It is equally consistent with a Linux-side console whose
getty emits nothing until it receives input, and with an MCU-side CDC port on a board carrying no
sketch that writes anything — and no sketch has been uploaded. The cold-connect variant was the
stronger version of the test, because boot-time output is the most likely unsolicited traffic, and
it also produced nothing.

**What this rules out.** Only that COM5 emits no unsolicited output. It does not narrow ownership.

**Next test, deliberately deferred.** Distinguishing the two cases requires either writing to the
port (a bare newline, to see whether a getty answers with a login prompt) or reaching the Linux
side over ADB and inspecting the USB gadget configuration. The ADB route is preferred: it is
non-destructive, it uses the sanctioned transport, and it answers the question directly rather than
by inference. Deferred until after the pending board software update, since the update changes
`adbd` and would invalidate any result taken beforehand.

**Revised architecture hypothesis, 2026-08-03.** The App Lab board software update lists
`arduino:zephyr`, `adbd`, `arduino-app-cli`, `arduino-cli`, `arduino-router` and `arduino-app-lab`
as on-board components. Two inferences follow, both consistent with the RouterBridge README's
reference to "an UART port routed by the zephyr core":

1. The MCU runs a Zephyr-based core, and the Bridge UART is provided by it.
2. `arduino-cli` is part of the **board's** software stack, not the host's. Sketch compilation
   therefore appears to happen on the QRB2210, which is a different model from classic Arduino
   workflows and reinforces that installing `arduino-cli` on the host would have been wrong.

**Transport observed 2026-08-03, after the board software update.** The host-to-board leg is no
longer a hypothesis. With App Lab running and connected:

```
adb process (PID 33104) : %LOCALAPPDATA%\Arduino15\packages\arduino\tools\adb\32.0.0\adb.exe
listening               : 127.0.0.1:5037   (ADB server, default port)
listening               : 127.0.0.1:8800   (same PID - consistent with an adb forward)
```

The ADB server on 5037 also showed several hundred sockets in `TIME_WAIT`, which is the signature
of many short-lived client connections — App Lab polling the board rather than holding one long
session.

**Conclusions supported by this evidence.**

1. The host reaches the board over **ADB**, using an `adb` binary that App Lab placed under the
   classic `Arduino15\packages` tools layout. That directory did not exist before App Lab was
   installed; it was created by the install and board update.
2. `127.0.0.1:8800`, listening on the same PID as the ADB server, is consistent with a forwarded
   port into the board — the plausible route by which host-side tooling reaches `arduino-router`.

**Still not established.** That 8800 specifically forwards to the router, and what protocol rides
it. Confirming means asking the running ADB server for its forward table, which has not been done
because App Lab currently holds the connection and disturbing a live session immediately after a
board update is not worth the information.

**Consequence for our design.** The original "PC writes `STATE:CALM` to a COM port" model is now
positively contradicted for the sanctioned path. Host-to-board traffic goes over ADB, and
Linux-to-MCU traffic goes over RouterBridge. COM5's role remains unexplained and unnecessary.

**Design constraint already captured.** The library README warns that "Calling `Bridge.call` from
within an RPC callback may cause an MCU–CPU IPC deadlock." Our button handling is exactly the
shape that invites this — an inbound event handler wanting to notify the host. Button events must
be queued and dispatched from the main loop, or sent with `notify()`, never with a nested
blocking `call()`. Recorded here because a deadlock during a live demo is unrecoverable inside a
five-minute slot.

**Recommendation to vendor.** State the router's client transport explicitly (socket path or
port), and document whether and how an external host can act as an RPC client. This is the first
question any team integrating a desktop application with a UNO Q will ask.

---

## CC-018 — USB selective suspend enabled ahead of single-shot board update

Severity S2. Area: Host configuration. Status: Open. Raised 2026-08-03.

**Observed.** Active scheme is Balanced. Queried ahead of the pending board software update:

```
Sleep timeout (AC)            : 0x00000000  (never)
Hibernate timeout (AC)        : 0x00000000  (never)
USB selective suspend (AC)    : 0x00000001  (ENABLED)
```

**Impact.** Sleep and hibernate are already disabled on AC, so those are not a threat. USB
selective suspend is enabled, and it permits Windows to suspend an idle USB device. The pending
operation writes a Zephyr core, `adbd`, the router and the App Lab runtime to the board over that
same USB connection. An idle window during a multi-component update is plausible, and a suspend
mid-write risks an interrupted update on the only board available.

**Recommendation.** Disable USB selective suspend for the duration of the update, and for demo
day:

```
powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0
powercfg /setactive SCHEME_CURRENT
```

Reversible by setting the index back to `1`. Record the original value before changing it.

**Applied 2026-08-03.** AC value changed `0x00000001` → `0x00000000`, verified by re-query. No
elevation was required. Sleep and hibernate re-checked afterwards and remain `never` on AC.

**Residual.** The **DC** (battery) value is still `0x00000001`. Only AC was changed, deliberately,
since that is what was authorised. If the machine is ever on battery during a write to the board —
a charger knocked out during setup, for instance — selective suspend would still apply. Worth
setting DC to `0` as well before demo day:

```
powercfg /setdcvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0
powercfg /setactive SCHEME_CURRENT
```

**Note for other teams.** Check power policy before any firmware or board-software write, not
after. Sleep timeouts are the obvious risk and were already safe here; USB selective suspend is
the less obvious one and was not.

---

## CC-019 — Board provisioning creates credentials that must never be committed

Severity S3. Area: Process / security. Status: Open. Raised 2026-08-03.

**Observed.** App Lab provisioning sets a board hostname and creates a Linux account on the
QRB2210. For this project: hostname `Seventh-Sense-Arduino-Board`, username `arduino`, with an
operator-chosen password.

**Impact.** The password is a credential for a Linux system that will be attached to the demo
machine. The repository is public at submission. Setup documentation is exactly the kind of file
where a working password gets pasted "temporarily" and then shipped.

**Rule.** The hostname and username may be documented; they are not secrets and reproducing the
setup requires them. **The password must never appear in the repository**, in setup instructions,
in issue-log entries, in commit messages, in screenshots, or in the demo video. Where a credential
is required, documentation says "operator-chosen password" and stops there.

**Action.** Review screenshots and any recorded demo footage for a visible password field before
publishing.

---

## CC-020 — No documented rollback or recovery for board software update

Severity S2. Area: Vendor documentation / release risk. Status: Open. Raised 2026-08-03.

**Observed.** App Lab prompts to install official board software as a set:

```
arduino:zephyr        0.90.0
adbd                  34.0.5-12arduino7
arduino-app-cli       0.12.1
arduino-app-lab       0.9.0
arduino-cli           1.5.1
arduino-router        0.9.0
```

No rollback path, recovery procedure, or failure-mode guidance was presented alongside the prompt,
and none was located in the documentation reviewed to date.

**Impact.** This is a single-shot operation against the **only** board, attached to the **only**
demo machine, with a fixed submission deadline. If the update fails or leaves the board in a
partial state, there is no documented route back and no spare hardware. The update is almost
certainly necessary — it aligns the on-board stack with host App Lab 0.9.0 — so the correct
response is not avoidance but treating it as a release operation.

**Mitigations applied.** Pre-update version set recorded above, so the starting state is known.
Power policy checked (CC-018). Direct USB-C connection, no hub. Host confirmed on AC.

**Recommendation to vendor.** State what happens if a board software update is interrupted, and
document a recovery procedure. Teams working against a deadline on sole-copy hardware need to know
the failure mode before they accept the prompt, not after.

---

## CC-021 — Two `adb` binaries at different versions can kill App Lab's connection

Severity S2. Area: Host configuration. Status: Open. Raised 2026-08-03.

**Observed.** Two `adb` executables exist on this host:

```
%LOCALAPPDATA%\Arduino15\packages\arduino\tools\adb\32.0.0\adb.exe   (App Lab's; currently RUNNING as the server)
%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe                     (Android SDK platform-tools)
```

Neither is on `PATH`. The Arduino copy owns the ADB server on `127.0.0.1:5037`. The board's own
daemon is `adbd 34.0.5-12arduino7`, so there is also client/daemon version skew between the
Arduino client at 32.0.0 and the board's 34.x daemon — noted, not currently causing a fault.

**Impact.** ADB permits exactly one server per host on port 5037, and a client whose version does
not match the running server **kills the server and restarts its own**. If the Android SDK `adb` is
invoked for any reason while App Lab is connected — by us, by a script, by an IDE extension, by
another tool that bundles platform-tools — it will terminate the server App Lab depends on and drop
the board connection.

The failure mode is bad because of when it happens: it presents as the board mysteriously
disconnecting from App Lab, with no obvious cause, at whatever moment something else touched `adb`.
Mid-demo, that reads as flaky hardware.

**Rules adopted.**

1. Never invoke a bare `adb`. Always call the Arduino binary by its full path, so the client
   version matches the running server.
2. Do not add either `adb` to `PATH`.
3. Before the demo, confirm no other tool is going to reach for platform-tools. Consider making
   the Android SDK copy temporarily unavailable for the duration of the event if anything is found
   to invoke it.
4. If the board drops out of App Lab for no apparent reason, check whether the ADB server was
   restarted before investigating the hardware.

**Note for other teams.** A pre-existing Android development environment on the same machine is a
realistic conflict with App Lab, and nothing warns you about it.

---

## CC-022 — Modulino default I2C addresses and current draw not published

Severity S3. Area: Vendor documentation. Status: Open. Raised 2026-08-03.

**Context.** Confirmed hardware for this project: UNO Q with **exactly one** Qwiic connector (4-pin
JST-SH, 3.3 V, I2C), and six Modulino modules — pixels, buttons, knob, distance, thermo, buzzer.
Each Modulino carries two Qwiic connectors wired in parallel, so all six chain off the board's
single connector. All are powered from the board's 3.3 V regulator through Qwiic.

**Gap 1 — addresses.** The library documentation states that "Each Modulino has a fixed I2C address
assigned by default" and provides an `AddressChanger` utility for resolving conflicts, but **does
not publish what those default addresses are**. A developer therefore cannot predict whether a
given set of modules will conflict before physically assembling the chain, nor write address
constants without first scanning the bus.

**Gap 2 — current draw.** No per-module current consumption figures were located. Arduino's own
guidance says to "be mindful of the total current draw of your chain to avoid overloading the
regulator" — which is correct advice that cannot be acted on without per-module numbers. For a
chain containing an LED module whose draw varies with brightness and lit-pixel count, this is the
difference between a design decision and a guess.

**Impact on this project.** Both gaps are worked around rather than blocking: addresses will be
discovered by I2C scan on the real chain, and power headroom will be established empirically by
adding one module at a time. But it means the power budget cannot be calculated in advance, only
observed — and on a live demo the failure mode of an overloaded 3.3 V rail is intermittent, which is
the worst kind of fault to diagnose under time pressure.

**Action adopted.** Do not hardcode I2C addresses from any source other than a scan of the actual
hardware. Keep pixel brightness low and explicit; never rely on the library's default, which differs
between the two `set()` overloads (25 versus 5). Add modules incrementally and re-verify the whole
chain at each step.

**Recommendation to vendor.** Publish the default I2C address per Modulino type, and a typical and
maximum current draw per module. For the Pixels module, state draw at representative brightness
levels. Teams are otherwise asked to respect a power budget they have no way to compute.

---

## CC-023 — No example named for RouterBridge; the reference lives inside Blink LED

Severity S3. Area: Vendor documentation / discoverability. Status: Open. Raised 2026-08-03.

**Observed.** App Lab's bundled examples contain **no** entry named RouterBridge, Bridge, RPC or
Router. The canonical RouterBridge reference implementation is the **Blink LED** example, which
states in its own description that it demonstrates Router Bridge communication between Python and
Arduino. Its structure:

```
python/main.py    Bridge.call("set_led_state", ...)
sketch/sketch.ino Bridge.begin(); Bridge.provide("set_led_state", ...)
sketch.yaml       targets arduino:zephyr
```

**Impact.** A developer arriving from the "Working with Arduino Router RPC" tutorial searches the
example list for a matching name, finds nothing, and reasonably concludes no example ships. Time is
then spent either hunting documentation or writing a first Bridge sketch from scratch — which is the
worst possible way to meet a new IPC mechanism, because a failure in your own first sketch is
ambiguous between platform and code.

Found here only by reading example descriptions rather than titles.

**Useful side effect.** `sketch.yaml` targeting `arduino:zephyr` independently corroborates the
Zephyr-based MCU core inferred from the board software manifest and from the RouterBridge README's
reference to "an UART port routed by the zephyr core".

**Recommendation to vendor.** Either name the example so it is findable from the tutorial, or
cross-link the tutorial to Blink LED explicitly. A one-line pointer would remove the whole problem.

---

## CC-024 — Python Bridge constraints discoverable only via forum, not documentation

Severity S2. Area: Vendor documentation. Status: Open. Raised 2026-08-03.

**Context.** Establishing how Python registers a handler for MCU-originated events — the exact
question Stage 2 of our validation plan turns on — required assembling evidence from a library
README, two forum threads and a third-party community project. An official **Bridge API Reference**
page does exist at `docs.arduino.cc/software/app-lab/bridge/bridge-api/`, but it renders client-side
and returns blank to automated retrieval (CC-010), so it cannot be consulted programmatically.

**Three constraints found only in forum discussion, each of which changes an architecture:**

1. **`arduino.app_utils.Bridge is not available` when Python runs outside App Lab's containerised
   app launcher.** If accurate, board-side Python must be packaged as an App Lab App rather than run
   as a standalone script. That is a structural requirement, not a detail, and it is not stated
   anywhere we could find in the documentation.
2. **Containerised Python has no display server access**, so GUI frameworks do not run on the board.
   Anyone planning a board-hosted UI discovers this after building it.
3. **Per-call RPC overhead makes per-sample streaming impractical.** The workable pattern reported
   is buffering on the MCU and polling in batches at a lower rate. The specific throughput figure
   quoted in that thread is internally inconsistent and is deliberately not reproduced here — but
   the guidance shape is credible and materially affects how sensor telemetry must be designed.

**Impact.** Each of these is the kind of constraint that invalidates a design after it is written
rather than before. Item 1 in particular determines whether a project's Python side can exist at
all in the form a developer first attempts.

**Action for this project.** The official Bridge API Reference must be read in a browser and its
contents confirmed before Stage 2 code is written. Nothing about the Python handler-registration API
will be treated as verified until that is done.

**Recommendation to vendor.** Server-render the Bridge API Reference, and document the containerised
execution requirement, the absence of a display server, and realistic RPC throughput guidance
alongside the API rather than leaving them to be rediscovered in the forum.

---

## CC-025 — App Lab project source lives on the board, not the host

Severity S2. Area: Platform design / project risk. Status: Open. Raised 2026-08-03.

**Status: REPORTED, NOT YET OBSERVED on this installation.** Arduino documentation and release
coverage state that App Lab stores project files directly on the UNO Q board — the app list
travelling with the board rather than the computer — and that App Lab provides one-click Export /
Import producing standard `.zip` archives.

This entry was originally written as "Observed." That was wrong: the claim came from documentation,
not from anything seen on our App Lab 0.9.0. Corrected 2026-08-03. **Promotion criteria:** observe an
Export control in the installed UI, use it, and inspect the archive contents.

**Impact if confirmed.** It would invert the usual assumption that source lives on the development
machine and the board holds only a build artefact. Consequences, in order of severity:

1. **The board is a single point of failure for source code, not merely for firmware.** A wipe, a
   failed board software update, or hardware loss takes the project with it. There is one board and
   no spare.
2. **Nothing is under version control by default.** Git on the host sees none of it until an export
   is performed. A developer can work for days believing they are covered by their repository.
3. **It complicates the baseline invariant.** Two of the three states that must correspond — the App
   Lab project and the programmed firmware — live on the board. Only the Git revision lives on the
   host, and it can only be synchronised through an explicit export step.

**Action adopted.** Export after **every** milestone, not only at tagged baselines. The exported
`.zip` is the mechanism by which the App Lab project state is brought under version control; without
it the repository is documentation of work rather than a copy of it.

**Note for other teams.** If you are used to a laptop-resident sketchbook, check where your source
actually lives before assuming your backups cover it.

---

## CC-026 — Official Blink example contradicts documented `provide_safe()` guidance

Severity S2. Area: Vendor example vs documentation. Status: Open. Raised 2026-08-03.

**Observed.** The Bridge API Reference states that handlers registered with `Bridge.provide()` run in
a high-priority background RPC thread, must be short and thread-safe, and that **`provide_safe()`
should be used when the handler touches Arduino APIs such as `digitalWrite` or `Serial`** — the safe
variant executing within the main `loop()` context instead.

Arduino's own Blink example does the opposite:

```cpp
Bridge.provide("set_led_state", set_led_state);   // not provide_safe

void set_led_state(bool state) {
    digitalWrite(LED_BUILTIN, state ? LOW : HIGH);   // an Arduino API, in a provide() handler
}
```

We ran it unmodified and it works. So the guidance is either conservative, or `digitalWrite` happens
to be tolerant, or there is a latent race that a single GPIO write at 1 Hz never exposes.

**Impact.** A developer reading the canonical reference learns the pattern the documentation warns
against. The example is the artefact people copy — it carries more weight than the prose.

For this project the discrepancy is not academic. Modulino handlers will call **I2C via `Wire`**,
which is far more state-heavy than a single GPIO write, and a partially completed I2C transaction
interrupted by thread context is a genuinely plausible fault. Worse, it would present as intermittent
module misbehaviour — indistinguishable at a glance from wiring or power problems.

**Decision.** Follow the **documentation**, not the example. All Seventh Sense handlers that touch
Arduino or Modulino APIs use `provide_safe()`. Deviating requires evidence, not the example's
precedent.

**Recommendation to vendor.** Either use `provide_safe()` in the example, or annotate it explaining
why `provide()` is acceptable for this specific case. Right now the two official sources disagree
with no indication which governs.

---

## CC-027 — Stage 3 attempt 1 stalled before first `mcu_event`; multi-argument RouterBridge messaging suspected

Severity S3. Area: Firmware / RouterBridge protocol validation. Status: Open. Raised 2026-08-04.

**Context.** First execution of Stage 3, the acknowledgment-gated RouterBridge round-trip test
(`stage3-roundtrip-test`).

**Observed.**

```
Build:          PASS
Upload:         PASS
Python startup: PASS

STAGE3_RT_READY target=30
STAGE3_ROUNDTRIP_FAIL reason=STALL last_seq=NONE waited_s=10.1
```

No `RT` lines were ever produced.

**What this proves.** The Python application started successfully, Stage 3's validation logic
executed, and stall detection worked exactly as designed — the explicit `STALL` verdict is itself
evidence the test harness fails loudly under a hang rather than blocking indefinitely.

**What was not exercised.** No `mcu_event` reached Python. `on_mcu_event()` was never invoked.
`Bridge.call("ack_event", ...)` never executed. `ack_event()` and `provide_safe()` were never
exercised. The acknowledgment gate was never evaluated.

**Primary diagnostic hypothesis.** Stage 3 introduced the project's first use of multi-argument
RouterBridge messaging:

```cpp
Bridge.notify("mcu_event", event_seq, last_ack);
```

with

```python
def on_mcu_event(seq, last_ack):
```

Every previously verified stage exercised single-argument messaging only —
`Bridge.call("set_led_state", led_state)` in Stage 1, `Bridge.notify("mcu_tick", counter)` /
`def on_mcu_tick(counter):` in Stage 2. The multi-argument packing/unpacking path — documented as
variadic in the official Bridge API Reference but never previously executed — is therefore the
first diagnostic suspect, not the acknowledgment-gated protocol itself.

**Lesson.** Even when API documentation advertises variadic signatures, introducing multiple new,
previously-unexercised API behaviours in the same experiment increases diagnostic ambiguity when it
fails. Future protocol stages should isolate serialization behaviour from protocol behaviour
whenever practical.

**Status.** Observation recorded only. No conclusion is made that RouterBridge has a
multi-argument defect. Further controlled experiments are required.

---

## CC-028 — RouterBridge rejected a Python `int` against a C++ `uint32_t` callback parameter; `bool` succeeded

Severity S2. Area: Firmware / RouterBridge type marshalling. Status: Resolved 2026-08-04.
Raised 2026-08-04.

**Context.** Stage 3 attempt 4 exercised `ack_event(uint32_t seq)` for the first time, via
`Bridge.call("ack_event", seq)` where `seq` is a plain Python `int` produced by unpacking
`on_mcu_event`'s packed payload. The identical single-argument call shape had just succeeded one
line earlier for `start_roundtrip(bool start)` with `Bridge.call("start_roundtrip", True)`.

**Observed.**

```
STAGE3_START_RPC_OK
ValueError: Request 'ack_event' failed:
Wrong type parameter in position: 0 (253)
```

**Root cause, sourced from primary library code, not inferred from the failure alone.**
`Bridge.provide_safe()` dispatches through `arduino-libraries/Arduino_RPClite`. Its
`RpcFunctionWrapper` (`src/wrapper.h`) deduces each callback's parameter types from the registered
C++ function signature and validates the incoming MessagePack value against that exact type via
`deserialize_single<T>()` (`src/rpclite_utils.h`), which calls `unpacker.unpackable(value)` — the
literal source of the `"Wrong type parameter in position: "` error text. That check is implemented
in the `hideakitai/MsgPack` library (`MsgPack/Unpacker.h`, declared as `Arduino_RPClite`'s
`MsgPack (>=0.4.2)` dependency), which provides two distinct `unpackable<T>()` overloads selected
by `std::is_signed<T>`:

- **Unsigned target types** (`uint32_t` among them) accept only the MessagePack *unsigned* integer
  wire-format family (`UInt7`/`UInt8`/`UInt16`/`UInt32`/`UInt64`); every other wire tag, including
  the signed family, falls through to `return false`.
- **Signed target types** (`int`, `int32_t`, etc.) accept *both* the signed and the unsigned
  wire-format families, subject only to a size check.

**What source inspection proves, versus what remains inferred.** The `unpackable<T>()` overload
rule above — unsigned targets accept only the unsigned wire-format family, signed targets accept
both — is read directly from `hideakitai/MsgPack` source and is not in question. Which wire tag
Python's msgpack encoder actually attached to `seq` in this run **was not directly captured**; no
wire-level sniff was performed, so that specific fact remains inferred, not observed. The
source-proven rule is consistent with Python having used the signed family, since that is the one
case the unsigned-only `uint32_t` overload would reject while `bool` — governed by its own
dedicated wire type, unrelated to either integer family — still succeeds. `int32_t` is expected to
work regardless of which specific family Python used, since the signed overload accepts both; a
pass on attempt 5 corroborates the fix without by itself pinpointing the exact wire tag Python
sent.

**Sources (primary, fetched directly).**

- `https://github.com/arduino-libraries/Arduino_RPClite` — `src/rpclite_utils.h`, `src/wrapper.h`
- `https://github.com/hideakitai/MsgPack` — `MsgPack/Unpacker.h`, the `unpackable<T>()` overload
  pair
- `https://raw.githubusercontent.com/arduino-libraries/Arduino_RPClite/main/library.properties` —
  confirms the `MsgPack (>=0.4.2)` dependency linking the two libraries

**Consequence for this project.** Any C++ callback parameter intended to receive a plain Python
integer must be declared as a **signed** type (`int`, `int32_t`, etc.), not an unsigned type,
regardless of whether the value itself is non-negative. `uint32_t` is not demonstrated safe for
plain Python `int` arguments anywhere in this project; it has only ever been exercised as an
internal MCU-side variable type and inside the packed `mcu_event` payload, never as a `Bridge.call`
parameter type in its own right until this attempt.

**Resolved 2026-08-04.** Stage 3 attempt 5 applied the fix — `ack_event(uint32_t seq)` changed to
`ack_event(int32_t seq)`, nothing else — and passed:

```
STAGE3_ROUNDTRIP_PASS trips=30 gaps=0 ack_rpc_ms_min=5.0 mean=6.2 max=7.4
```

**Precise conclusion.** In this tested path, `int32_t` accepted the Python integer where
`uint32_t` did not. This corroborates the general `unpackable<T>()` overload rule sourced from
`hideakitai/MsgPack` — signed C++ targets accept both signed and unsigned MessagePack integer wire
families, unsigned targets accept only the unsigned family — but does not, by itself, independently
confirm which specific wire tag Python's encoder used; no wire-level capture was performed. The
practical rule for this project stands regardless: any C++ RouterBridge callback parameter
receiving a plain Python integer must be declared as a signed type.

**Independently reproduced 2026-08-04.** Stage 3 recovery testing — a fresh import of the
committed `stage3-roundtrip-test.zip` into App Lab, not the same App Lab session that originally
passed — reached `STAGE3_ROUNDTRIP_PASS trips=30 gaps=0 ack_rpc_ms_min=5.6 mean=6.5 max=8.2`. The
`int32_t` fix is therefore not a one-off or session-specific result: it reproduces cleanly from a
cold import, build, and upload.

---

## CC-029 — `adb reverse` abandoned as the board→Windows transport

Severity S2. Area: Firmware / integration transport. Status: Resolved (abandoned in favor of
CC-030). Raised 2026-08-05.

**Context.** B5 (Windows↔board data transport) required picking a mechanism. `adb reverse` was the
leading hypothesis, since App Lab's own `adb` process was already observed forwarding a port
(see B5 in the handoff doc). Investigated in two steps, one variable at a time.

**Step 1 — `127.0.0.1:8899` directly.** `adb -s <serial> reverse tcp:8899 tcp:8899` established;
a Windows-side listener bound and waited. App Lab's board-side Python connected to its own
`127.0.0.1:8899` and got `ConnectionRefusedError: [Errno 111]`. Isolated via `adb shell` (root
namespace, not App Lab's container): a plain `python3` process in the root shell reached the same
tunnel successfully. **Root cause: App Lab's Python runs in a separate network namespace from the
root/`adbd` namespace where `adb reverse` actually terminates the tunnel** — the container's own
`127.0.0.1` is a different loopback entirely, consistent with the earlier CC-024 finding that App
Lab runs board-side Python inside a containerised launcher.

**Step 2 — via the container's own default gateway, `172.25.0.1:8899`.** Read from
`/proc/net/route` inside App Lab's own Python process (technology-agnostic — works regardless of
container implementation). Connecting to the gateway succeeded — a real TCP handshake completed —
but the payload never arrived (`ack=b''`, then confirmed empty again after adding a correct
`shutdown(SHUT_WR)` + ack-wait handshake to rule out a send/close race). **Root cause not
established.** The gateway path proves the container can reach *something* at that address, but
not that `adb reverse`'s tunnel is bound to the interface facing the container, as opposed to only
root's loopback.

**Action.** Abandoned. Not re-attempted. See CC-030 for the replacement transport.

**Recommendation to vendor.** Document whether `adb reverse` tunnels bind to all interfaces in the
device's root network namespace or only loopback, and state plainly that App Lab's Python runs in
its own network namespace, separate from what a plain `adb shell` session sees.

---

## CC-030 — Direct LAN established as the production board→Windows transport

Severity S2 (positive finding). Area: Firmware / integration transport. Status: Resolved
2026-08-05.

**Context.** Following CC-029, direct LAN was tried as the fallback: UNO Q on its own Wi-Fi
interface, Windows laptop on its own Wi-Fi interface, same `192.168.1.0/24` network, no `adb`
involved at all.

**Observed.**

```
UNO Q Wi-Fi:    192.168.1.254
Windows Wi-Fi:  192.168.1.81
Firewall rule:  SeventhSense B5A LAN test, inbound TCP 8900, Private profile
```

Raw reachability: App Lab Python → `192.168.1.81:8900`, exact fixed payload received byte-for-byte
by a Windows listener bound to `0.0.0.0` (not `127.0.0.1` — must be reachable from the LAN
interface, not just loopback). Then real ingestion: one `button.helpful` `LiveSignalEvent` POSTed
to the actual backend at `192.168.1.81:8420/api/v1/signals/batch`, confirmed by both the board's
own `status=200 body={"accepted":1}` and the backend's own request log
(`192.168.1.254 ... "POST /api/v1/signals/batch HTTP/1.1" 200 OK`).

**Conclusion.** Direct LAN is the production transport for board→Windows ingestion. See CC-034 for
what is not yet production-safe about the current configuration.

---

## CC-031 — Knob proven functional but intermittent across runs

Severity S3. Area: Firmware / Modulino Knob. Status: Open. Raised 2026-08-05.

**Observed.** In one run, turning the knob produced no `EVENT knob.intensity=...` at all despite
`module_inventory` confirming the Knob module was found. Temporary raw-value instrumentation
(`KNOB_RAW_DEBUG`, since removed) showed raw values changing correctly within `0–100` and the
existing clamp/change-detection logic firing correctly — `knob.set(50)` was therefore **not**
applied, since the evidence did not support the out-of-range hypothesis that motivated it. In a
later run, the same unmodified code produced correct, continuous `EVENT knob.intensity=...` output
end-to-end through the forwarding worker. A subsequent regression report, prompted by a suspected
code change, was checked by direct diff against the last known-working version and found **no
code-level difference** in the surviving logic.

**Not established.** Whether the intermittency is caused by `ModulinoKnob::begin()`'s own internal
self-test (sourced from `arduino-libraries/Arduino_Modulino`: `begin()` writes `100`, reads back,
and if that doesn't round-trip correctly, sets an internal `_bug_on_set` flag and writes the
*negated* original reading instead of restoring it) producing different starting counter values on
different runs, or something else. This is named as the leading hypothesis because it is a real,
sourced mechanism already on record — not confirmed.

**Action.** None applied. Do not call `knob.set(50)` or otherwise alter Knob initialization without
new evidence — the one time this was considered, the raw-value evidence available at the time did
not support it.

---

## CC-032 — Arduino signal names/units accepted by ingestion but not aligned to canonical scoring features

Severity S2. Area: Firmware/backend integration. Status: Open. Raised 2026-08-05.

**Observed, from `apps/windows-control-surface/backend` source directly, not assumed.**
`LiveSignalEvent.unit` is an unconstrained optional string (no enum/`Literal`), so the board's
current `signal_type`/`unit` choices (`distance.mm` in millimetres, `thermo.celsius`/
`thermo.humidity`, `knob.intensity` on 0–100, `button.helpful`/`button.not_helpful`) are all
schema-valid and are being accepted by `POST /api/v1/signals/batch` today.

But `app/features/windowing.py` keys the real feature-aggregation path directly off `signal_type`,
and `configs/feature_schema.v1.yaml` defines the canonical arduino-group features as
`screen_distance_mean_cm`/`screen_distance_min_cm` (centimetres, via a dual-aggregate mapping keyed
on the raw name `screen_distance_cm`), `ambient_temperature_mean_c` (unit spelled `celsius`, not
`C`), and `knob_self_report` (unit `unitless_0_10`, a 0–10 scale). Separately, button feedback is
modeled as `helpful_feedback` — a non-aggregatable boolean in the `intervention_feedback` group,
intended to flow through `POST /interventions/{id}/feedback`, not the generic signals stream.

**Impact.** None of the board's current events currently become a scored feature. They are
recorded but functionally inert to the scoring pipeline until renamed/rescaled or adapted.

**Action.** Deliberately deferred. The current names/units were preserved as-is through the B5-A
transport-robustness work specifically to keep that work to one variable (transport) rather than
two (transport and schema alignment). Alignment is separate, explicitly open work.

---

## CC-033 — Windows→board command transport not yet integrated

Severity S2. Area: Firmware/backend integration. Status: Open. Raised 2026-08-05.

**Observed.** The board registers three `Bridge.provide_safe()` output commands —
`pixels_state(int32_t state_code)`, `buzzer_once(int32_t ignored)`, `outputs_clear(int32_t
ignored)` — verified working when triggered directly (a since-removed board-side bench self-test
exercised all six Pixels states and one buzzer tone successfully before this document's Slice 4).
Nothing on the Windows side calls them. The board→Windows direction (CC-030) does not imply the
reverse direction works or has even been attempted at the transport level.

**Action.** Not started. Next integration slice once this documentation pass lands.

---

## CC-034 — Current transport configuration is not production-safe

Severity S2. Area: Firmware/backend integration / deployment. Status: Open. Raised 2026-08-05.

**Observed.** Three concrete gaps, each confirmed during the B5-A work:

1. The backend must be bound to an interface reachable from the LAN (e.g. `0.0.0.0:8420`), not the
   `127.0.0.1`-only default a dev server commonly uses — confirmed necessary, not yet made a
   documented/enforced startup requirement.
2. A Windows Firewall inbound rule for TCP `8420` (and, during testing, `8900`) on the `Private`
   profile was required and had to be added manually — not part of any setup script.
3. `WINDOWS_SIGNALS_URL` is a hardcoded literal (`http://192.168.1.81:8420/...`) in board-side
   Python — tied to one laptop's current DHCP-assigned address, which can change on reconnect and
   will not match any other machine.

**Action.** None applied yet. Documented as a known gap ahead of any demo-day or multi-machine use.

---

## CC-035 — Daemon forwarding worker has no verified graceful shutdown hook

Severity S3. Area: Firmware/backend integration. Status: Open. Raised 2026-08-05.

**Observed.** The board-side forwarding worker runs as `threading.Thread(daemon=True)`. No
shutdown/lifecycle hook was found documented or otherwise evidenced for App Lab's `App.run()` in
anything researched this session. Consequence, stated plainly rather than papered over: on Stop,
the daemon thread is killed abruptly along with the process — any batch still queued in
`forward_queue`, or any HTTP request already in flight, is lost, not gracefully drained.

**Action.** None applied — no shutdown API was invented to work around this. If App Lab is later
found to expose one, wiring it in is a small follow-up, not a redesign.

---

## Open items to resolve before demo day

1. CC-018 — disable USB selective suspend **before** accepting the board software update. Record
   the original value first.
2. CC-020 — treat the board software update as a release operation: pre-update version set
   recorded, power policy fixed, direct USB connection, no interruption. Re-record the component
   versions afterwards and confirm the board re-enumerates.
3. CC-009 / CC-008 — record the SHA-256 of the App Lab installer actually used and pin that
   version in setup instructions. The install is done, but "download the current version" is still
   not a reproducible instruction, and reproducibility is a scored criterion.
4. CC-019 — confirm no board password appears in the repository, setup docs, screenshots or demo
   footage before submission.
5. CC-014 — pin the interpreter and ship a virtual environment for PC-side tooling.
6. CC-006 — direct USB-C connection only. Verify once on demo hardware in the demo room, on the
   port that will be used on the day.
7. CC-017 — establish the host-to-board transport before any protocol work. Two passive serial
   reads returned zero bytes and settled nothing. Resolve over ADB after the update. Until then,
   treat "PC talks to the sketch over serial" as unverified and do not build on it.
8. Fallback path must be exercised, not merely written. A simulated-device mode that has never
   been run is not a fallback.

## Candidates for vendor feedback

Ordered by how much they would help the next team, not by severity to us.

| ID | Audience | Ask |
| --- | --- | --- |
| CC-009 | Arduino release engineering | Attach installers to releases, or publish a versioned URL with checksums |
| CC-008 / CC-013 | Arduino | Publish App Lab to winget; make it clear that CLI/IDE is not the UNO Q path |
| CC-012 | Arduino | State supported CPU architectures explicitly; label the ARM64 download |
| CC-010 | Arduino documentation | Server-render docs, or publish the source Markdown |
| CC-011 | Arduino support | Stop returning 403 to non-browser clients for public articles |
