# b5-bridge

Investigation and current production configuration for B5 — how the UNO Q's board-side Python
(running inside App Lab) reaches the Windows host. Full attempt-by-attempt evidence is in
`feedback/issue-log.md`, CC-029 and CC-030; this file documents the outcome and current config.

## Abandoned: `adb reverse`

Two things were tried, in sequence, one variable at a time:

1. **`127.0.0.1:8899` directly**, via `adb reverse tcp:8899 tcp:8899`. Failed —
   `ConnectionRefusedError` (errno 111) from inside App Lab's own Python. Root-caused via `adb
   shell` (a plain `python3` in the root namespace reached the same tunnel successfully): **App
   Lab's Python runs in a separate network namespace from the root/`adbd` namespace where `adb
   reverse` actually terminates the tunnel.**
2. **The container's own default gateway, `172.25.0.1:8899`** (read from `/proc/net/route` inside
   App Lab's Python — technology-agnostic, doesn't assume Docker specifically). The TCP handshake
   succeeded, but the payload never arrived — confirmed even after adding a correct
   `shutdown(SHUT_WR)` + ack-wait handshake to rule out a send/close race. Root cause not
   established.

**`adb reverse` is not used in production and should not be re-attempted for this purpose** unless
new evidence changes the picture — see CC-029.

## Production: direct LAN

Board and host on the same Wi-Fi network; no `adb` involved.

```
UNO Q Wi-Fi:    assigned by the current Wi-Fi network
Windows Wi-Fi:  10.73.51.82
Backend port:   8420  (must be bound to an interface reachable from the LAN, not 127.0.0.1-only)
Firewall:       inbound TCP 8420 allowed, Private profile
```

Board-side Python posts `LiveSignalEvent`-shaped batches directly to
`http://10.73.51.82:8420/api/v1/signals/batch` — see
`firmware/arduino-unoq/apps/seventh-sense-sensors/README.md` for the forwarding architecture
(bounded queue, daemon worker, batching, retry/backoff).

## Known production gaps (see `feedback/issue-log.md` CC-034/CC-035)

- The Windows-side IP (`10.73.51.82`) is hardcoded and tied to one machine's current DHCP-assigned
  address — not portable, not production-safe as-is.
- The backend must be started bound to a LAN-reachable interface and the firewall rule must exist;
  neither is currently enforced by a setup script.
- The forwarding worker is a daemon thread with no verified App Lab shutdown hook — anything queued
  or in flight is lost on Stop.

## `archive/`

Raw diagnostic scripts used during the investigation above, kept as evidence rather than deleted —
see [`archive/README.md`](archive/README.md).
