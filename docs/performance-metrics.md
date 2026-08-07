# Performance and Reliability Evidence

Only measurements captured from a real run are listed as results. UI values
that change at runtime are read from the active backend rather than hardcoded.

## Measured

| Boundary | Evidence | Scope |
|---|---|---|
| RB3 feature acknowledgement | p50 42 ms, p95 79 ms, mean 48.6 ms | One five-event local physical-device validation run |
| RB3 privacy invariant | 5 captured / 5 discarded | Same physical-device validation run |
| Galaxy Watch 7 support | Guided-breath command reached `STARTED`; physical haptic actuator acknowledged | Physical watch, direct-backend session, 2026-08-06 |
| Windows inference | Displayed live from `last_latency_ms` | Per inference; hardware/backend configuration dependent |

The RB3 latency sample is evidence of the tested path, not a production SLA.

## Reliability behavior implemented

- Per-device freshness determines whether evidence remains active.
- Slow Arduino environmental signals have a bounded five-minute hold and
  expose their age instead of oscillating between present and missing.
- Device command results are independent (`dispatched`, `unavailable`, or
  `failed`); one unavailable surface does not erase the others.
- RB3 and Android transports reconnect and retain explicit connection state.
- Automatic support is gated by cross-modal evidence and confidence.

## Required before a production claim

- Sustained multi-device soak test including Wi-Fi interruption/recovery.
- End-to-end signal-to-intervention p50/p95/p99 over a documented sample size.
- CPU/NPU/memory and battery measurements under background operation.
- Model performance evaluated on deployment-representative, consented data.
- Calibration, drift, false-alert, and demographic/generalization analysis.
- Security review of pairing, command authentication, and LAN exposure.

Do not convert the currently measured demo evidence into a medical,
production-readiness, or accuracy claim.
