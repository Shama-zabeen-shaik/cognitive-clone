# Architecture

Seventh Sense is one local Cognitive Clone expressed through several device
surfaces. Devices do not compete to be the "first trigger". Each contributes
time-bounded evidence to one shared state, and confidence falls when a stream
is missing, stale, low-quality, or has an immature personal baseline.

```text
Galaxy Watch 7   RB3 Gen 2       Galaxy phone       Arduino UNO Q
body/activity    posture/presence digital context   room/workspace
derived signals derived scalars  consent surface    sensors + ambience
       \              |               |               /
        +-------------+---------------+--------------+
                              |
                    local REST/WebSocket transport
                              |
                Snapdragon X Elite Windows laptop
                normalize -> window -> score -> fuse
                -> confidence -> explain -> recommend
                              |
                   user-consented orchestration
                              |
                  watch + phone + Arduino response
```

## Runtime contract

1. **Sense locally.** Each device reduces its hardware input to bounded,
   non-identifying features. RB3 discards raw frames after derivation.
2. **Normalize without hiding provenance.** Hardware-facing fields remain
   auditable. The backend mirrors Arduino millimetres, centidegrees, humidity,
   and knob intensity into the canonical model feature schema.
3. **Fuse with freshness.** Four external modalities are expected: watch,
   RB3, phone, and Arduino. Connection alone is not evidence; a modality counts
   only while its derived samples are fresh.
4. **Expose uncertainty.** Contextual confidence combines modality coverage,
   signal quality, cross-modal support, baseline maturity, and capped research-
   model support. A single device cannot yield 100% confidence.
5. **Recommend before interrupting.** Automatic support requires both enough
   confidence and at least two independent attention sources. The user can
   always deliberately start or stop a support moment.
6. **Coordinate surfaces.** One support request can dispatch a meeting-safe
   phone prompt, watch haptics, and Arduino ambient pixels. Each result is
   reported independently, so partial availability is never presented as a
   complete success.

## Truth and safety boundaries

- Wrist skin temperature is not core body temperature.
- Room temperature and humidity come from the Arduino Thermo module.
- Cognitive load, focus stability, fatigue, and support readiness are
  probabilistic wellness/research signals, not medical findings.
- Five-day benchmark rows are labeled `research`; live personal rows are
  labeled `live`; missing future rows are labeled `pending`.
- Runtime processing is local in the current architecture. Public benchmark
  acquisition and model training are separate development activities.

## Implemented transports

| Surface | Inbound evidence | Outbound support |
|---|---|---|
| Galaxy Watch 7 | Direct backend WebSocket | Haptic/display command with acknowledgement |
| RB3 Gen 2 | Direct Wi-Fi WebSocket; USB ADB remains the recovery path | Pause, resume, recalibrate commands |
| Galaxy phone | Direct backend WebSocket | Nudge/breath/cancel command |
| Arduino UNO Q | Board Python to backend HTTP | LAN command endpoint to RouterBridge pixels/buzzer |

The Arduino outbound endpoint is implemented in source but must be deployed to
the physical App Lab project before it can be called on a board running the
older image. See its app README for the verification state.

## Related docs

- [`dashboard.md`](dashboard.md)
- [`privacy-and-limitations.md`](privacy-and-limitations.md)
- [`device-integration.md`](device-integration.md)
- [`rb3-real-device-validation.md`](rb3-real-device-validation.md)
