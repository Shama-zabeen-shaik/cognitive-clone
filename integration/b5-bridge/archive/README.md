# Archived diagnostics

Throwaway scripts from the B5 transport investigation (see `../README.md`), kept as evidence rather
than deleted. Neither is used by production code.

- **`diagnostic_receiver.py`** — raw TCP listener on `127.0.0.1:8899`, used across the whole `adb
  reverse` investigation: first to observe the `ConnectionRefusedError` from App Lab's Python, then
  (via `adb shell`, a plain root-namespace `python3`) to confirm the tunnel itself worked, then
  again against the discovered gateway `172.25.0.1:8899`, where the connection succeeded but the
  payload never arrived. See `feedback/issue-log.md` CC-029.

- **`diagnostic_receiver_lan.py`** — raw TCP listener bound to `0.0.0.0:8900`, used to prove direct
  LAN reachability (UNO Q Wi-Fi → Windows Wi-Fi) before any real HTTP ingestion was attempted. See
  `feedback/issue-log.md` CC-030.
