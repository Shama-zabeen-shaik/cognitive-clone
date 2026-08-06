# Serial Commands (Skeleton) — Arduino UNO Q

**Superseded 2026-08-05 — do not implement.** This skeleton assumed a USB-serial
(COM port) protocol. That assumption was investigated during bring-up and is
**not** how the board communicates: the UNO Q's serial port role was never
established as anything, and the actual, verified transport is Arduino
RouterBridge (MCU↔board Python) plus direct-LAN HTTP (board↔Windows), not
serial at all. See
[`firmware/arduino-unoq/apps/seventh-sense-sensors/README.md`](../../firmware/arduino-unoq/apps/seventh-sense-sensors/README.md)
and [`integration/b5-bridge/README.md`](../../integration/b5-bridge/README.md)
for the real, verified protocol. Kept below, unmodified, as a historical
record of the original (incorrect) design assumption — marked wrong in place
rather than deleted, per this project's practice.

---

Skeleton for the Arduino UNO Q serial command protocol. TBD/to be finalized
once firmware is written — do not treat these as final until verified
against the actual firmware implementation.

## Outbound (control surface → Arduino UNO Q)

- `PIXEL:SET:<r>,<g>,<b>` — set ambient pixel feedback color.
- `BUZZER:PULSE:<ms>` — trigger a gentle buzzer cue for `<ms>` milliseconds
  (optional module).

## Inbound (Arduino UNO Q → control surface)

- TBD — button press events (module: `buttons`)
- TBD — knob position events (module: `knob`)
- TBD — distance/presence readings (module: `distance`)
- TBD — thermo readings (module: `thermo`)

## Framing

- TBD — verify against device SDK for baud rate, line termination, and
  ack/nack behavior once firmware exists.

## Related

- [`../schemas/arduino_event_frame.schema.json`](../schemas/arduino_event_frame.schema.json)
- [`../../firmware/arduino-unoq/README.md`](../../firmware/arduino-unoq/README.md)

## Cognitive Buddy semantic commands

The commands below describe the verified RouterBridge/LAN control intent, not
the historical serial skeleton above. Pixels are the primary non-disruptive
output. The optional buzzer and all audio stay disabled in meeting-safe mode.

- `BUDDY:AMBIENT_ONLY` — soft teal or warm-white pixels; no buzzer.
- `BUDDY:RECOVERY` — soft green/teal acknowledgement after a reset.
- `BREATHING:START` — soft blue pixel pulse after the phone user accepts.
- `BREATHING:STOP` — return pixels to the ambient state.
- `STATE:CALM`, `STATE:LOAD_RISING`, `STATE:OVERLOAD` — green, amber, and
  soft non-flashing red state cues.
- `AUDIO:START` / `AUDIO:STOP` — local phone/laptop actions only; never a
  default physical intervention.
