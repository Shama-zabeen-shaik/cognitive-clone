# integration/

Board↔Windows integration work for Seventh Sense — everything that lives outside both the Arduino
firmware (`firmware/arduino-unoq/`) and the Windows backend/dashboard
(`apps/windows-control-surface/`), because it's neither: it's the transport connecting them.

## Contents

- [`b5-bridge/`](b5-bridge/README.md) — the B5 investigation: how the UNO Q's board-side Python
  reaches the Windows host at all. Documents both the abandoned `adb reverse` approach and the
  direct-LAN transport that replaced it and is now production.

See `feedback/issue-log.md` (CC-029 through CC-035) and
`handoff/arduino-unoq-bringup-prompt.md` (Stage 4 / B5-A result) for full evidence and open issues.
