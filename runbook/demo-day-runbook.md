# Demo Day Runbook — Seventh Sense / Cognitive Clone

Operational checklist for the Qualcomm Snapdragon Multiverse Hackathon demo.

Every item here comes from something actually observed during bring-up on this exact hardware. It
is not generic advice. Where an item exists because of a specific finding, the issue ID is cited so
you can read the evidence in `feedback/issue-log.md`.

**Target hardware:** Dell Latitude 7455, Snapdragon X Elite X1E80100, Windows 11 Pro build 26100,
ARM64. This is both the development machine and the demo machine — there is no second unit, and
there is no spare Arduino UNO Q.

---

## THE ONE THAT WILL BITE YOU

**Your laptop is currently powered through the USB-C monitor cable. There will be no monitor at the
venue.**

Bring the actual Dell charger. Then, at least once **before** the event, test the configuration you
will actually use on the day: charger in one USB-C port, UNO Q in the other, no monitor. Confirm the
board still enumerates and App Lab still connects.

This matters because USB-C power delivery negotiation can affect what the other port offers, and
you have never run the board in that configuration. Everything validated so far was validated with
the monitor supplying power. Do not assume it transfers.

---

## T-minus 1 week

- [ ] **Test the venue power configuration.** Charger + board, no monitor. See above. Highest
      priority item on this page.
- [ ] **Disable App Lab automatic updates.** App Lab has an auto-update mechanism. An update landing
      on demo day changes tooling behaviour hours before you present, with no time to revalidate.
      Pin what works. (CC-009)
- [ ] **Record the exact working version set** and keep it where you can read it under pressure:
      App Lab version (window title bar) and the board component versions from the board settings
      page — `arduino:zephyr`, `adbd`, `arduino-app-cli`, `arduino-cli`, `arduino-router`,
      `arduino-app-lab`. (CC-020)
- [ ] **Defer Windows Update.** Set active hours to cover the whole event, or pause updates. A
      forced reboot or a driver change mid-event is unrecoverable in a five-minute slot.
- [ ] **Set USB selective suspend off for DC as well.** AC is already done. If the charger is
      knocked out at any point, DC applies. (CC-018)
      ```
      powercfg /setdcvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0
      powercfg /setactive SCHEME_CURRENT
      ```
- [ ] **Scan and pin the I2C addresses** of all six Modulino modules. Addresses are not published;
      discover them on the real chain and write them down. Do not leave discovery to demo day.
      (CC-022)
- [ ] **Fix the pixel brightness values** and stop relying on library defaults. The two `set()`
      overloads default to different brightnesses (25 versus 5), and brightness is current draw on a
      shared 3.3 V rail. (CC-022)
- [ ] **Exercise the fallback mode end to end.** A simulated-device mode that has never been run is
      not a fallback. Run it, watch the dashboard show `Arduino: simulated mode`, confirm the demo
      still tells its story with no board attached.
- [ ] **Confirm you can roll back to a tagged known-good state.** Every stage that passed should be
      committed and tagged. Exercise at least one recovery before the event, in full:
      **checkout → import the `.zip` into App Lab → build → upload → verify the hardware behaves**.
      A `git checkout` alone is not a recovery test — firmware persists on the STM32 and survives it,
      so a clean working tree proves nothing about the board.
      *Done once already:* `unoq-routerbridge-baseline` (commit `9a1ecde`) was recovered end-to-end
      on 2026-08-03 and rebuilt successfully from the committed archive. Repeat for whichever tag is
      your fallback on the day.
- [ ] **Verify the baseline invariant holds** for the tag you would fall back to: Git revision, App
      Lab project, and the firmware actually programmed onto the board must all correspond to the
      same source revision. They drift independently. A tag whose three states have not been
      reconciled is untrusted no matter how recently it was made.
- [ ] **Export the App Lab project and commit the `.zip`.** Arduino's documentation indicates
      project source resides on the board rather than the PC (CC-025 — reported, pending
      confirmation here). The action is correct either way: until you export, your repository
      documents the work rather than containing it.
- [ ] **Never rebuild on stage.** First-run build + upload + start measured at ~1 min 46 s — about a
      third of a five-minute slot. Everything is built, uploaded and verified before you present.
- [ ] **Record a backup video** of the full working demo. If hardware fails on the day, you present
      the video rather than debugging in front of judges.
- [ ] **Build and test the Windows `.EXE` / `.MSIX`** on this machine. It is a submission
      requirement. Test it as a fresh install, not from your dev tree.
- [ ] **Capture latency numbers** while things are calm. Technical Implementation is scored on
      latency, resource use and energy efficiency. You cannot measure this while presenting.
- [ ] **Push everything.** Code must be open source at submission. Confirm README, setup steps, run
      steps, dependencies, licence and team details are all present and accurate.
- [ ] **Scrub for secrets.** No board password anywhere — not in docs, commits, screenshots, or the
      demo video. Check recorded footage frame by frame if a password field was ever on screen.
      (CC-019)

## Pack list

- [ ] Dell charger — **not optional**, see above
- [ ] Arduino UNO Q
- [ ] The USB-C cable proven to work with the board (data-capable, already validated)
- [ ] A second known-good USB-C data cable as backup
- [ ] All six Modulino modules: pixels, buttons, knob, distance, thermo, buzzer
- [ ] Qwiic cables — you need **six** for a full chain (board to module 1, then five between
      modules). Bring spares; they are small and easy to lose
- [ ] YubiKey, if you need it to authenticate to GitHub at the venue
- [ ] Something to secure the board and cable to the table — tape or a clip

## Night before

- [ ] Full cold-boot rehearsal. Shut down, start up, plug in, run the whole demo start to finish
      without shortcuts. Cold boot exposes things a warm machine hides.
- [ ] Charge to 100%.
- [ ] Confirm the repo is pushed and the working tree is clean.
- [ ] Re-verify sleep and hibernate are still `never` on AC — Windows updates and policy changes can
      silently reset power settings.

## At the venue — setup

- [ ] **Plug the UNO Q directly into a laptop USB-C port.** Not a hub, not a dock, not a monitor,
      not an adapter. This is the single most repeatable hardware rule from bring-up. (CC-006)
- [ ] Laptop on AC before connecting the board.
- [ ] Verify enumeration before you need it:
      ```powershell
      Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match "VID_2341" } |
        Select-Object Status, Class, FriendlyName | Format-Table -AutoSize
      ```
      Expect **three** interfaces — USB Composite Device, ADB Interface, USB Serial Device — all
      `Status = OK`.
- [ ] Open App Lab and let it fully connect **before** the demo starts. Do not hot-plug on stage.
- [ ] **Decline any update prompt.** App Lab update, board software update, Windows update — all no,
      today. (CC-020)
- [ ] Attach the Modulino chain and confirm every module responds before you are on the clock.
- [ ] Secure the cable. A board that shifts mid-demo and drops USB looks exactly like a crash.

## Five minutes before

- [ ] Turn on Do Not Disturb / Focus Assist. No notification toasts during the demo or recording.
- [ ] Disable screen lock and dynamic lock for the duration.
- [ ] Close anything that might touch `adb` — Android Studio, any IDE with a device plugin, any
      script bundling platform-tools. (CC-021)
- [ ] Close anything that might open a COM port.
- [ ] Confirm the board is still enumerated and App Lab still shows it connected.
- [ ] Have the fallback ready to trigger without thinking about it.
- [ ] Have the backup video open in a background tab.

---

## Known failure signatures

Read this column-by-column under pressure. Each row is a real mechanism identified during bring-up,
not a guess.

| Symptom | Most likely cause | Action |
| --- | --- | --- |
| Board vanishes from App Lab for no reason | ADB server was killed and restarted by a second `adb` client (CC-021) | Restart App Lab. **Do not** start unplugging hardware — that is not the fault |
| Pixels flicker, board resets, behaviour is intermittent | 3.3 V regulator overload from chain current draw, worst with bright pixels (CC-022) | Drop pixel brightness. Detach non-essential modules. Intermittent faults here are power, not code |
| Windows shows a USB-C insufficient-power warning | Board is connected through a hub, dock or monitor (CC-006) | Move it to a direct laptop USB-C port |
| No COM port appears at all | Charge-only cable, or hub path | Swap to the validated cable. Connect directly |
| `ModuleNotFoundError` on a Python serial script | Wrong interpreter — `python` is 3.11.0, `py` is 3.12.10 (CC-014) | Invoke the pinned venv interpreter by explicit path |
| Board present in Windows but App Lab cannot reach it | ADB transport problem, not USB | Check enumeration first. If three interfaces are `OK`, the USB layer is fine — restart App Lab |
| Everything looks connected but nothing responds | Sketch not running, or I2C address mismatch | Verify with the known-good RouterBridge example before blaming project code |

## Standing rules

1. **Never invoke a bare `adb`.** Two `adb` binaries exist on this machine at different versions.
   ADB permits one server per host, and a mismatched client kills the running server — dropping App
   Lab's board connection. Always call App Lab's binary by full path. Neither is on `PATH`; keep it
   that way. (CC-021)
2. **COM5 is not the application transport.** The host reaches the board over ADB. COM5 is
   enumerated but unused by our design. Do not let anything open it. (CC-017)
3. **Direct USB-C connection only.** No hub, no dock, no monitor passthrough. (CC-006)
4. **Decline all updates during the event.** (CC-009, CC-020)
5. **Never speak or show the board password.** (CC-019)

## If the hardware fails during the demo

Do not debug on stage. You have two prepared outs — use them immediately rather than spending your
slot troubleshooting:

1. Switch to **simulated mode**. The dashboard shows `Arduino: simulated mode` and the story
   continues. This is why the fallback exists and why it must be rehearsed.
2. If the whole machine is compromised, play the **backup video**.

A demo that degrades gracefully reads as engineering maturity. A demo that stalls while someone
reseats a cable does not.

## After the event

- [ ] Restore USB selective suspend (`0x00000001` for AC and DC) if you want the power saving back.
- [ ] Re-enable Windows Update and App Lab auto-update.
- [ ] Complete `feedback/issue-log.md` and send the vendor-feedback items to Arduino.

## Related documents

| File | Purpose |
| --- | --- |
| `feedback/issue-log.md` | Numbered evidence for every item cited here |
| `handoff/arduino-unoq-bringup-prompt.md` | Full verified/unverified technical state |
| `docs/device-fallback-plan.md` | Fallback behaviour detail |
| `presentation/backup-demo-plan.md` | Presentation-side contingency |
