# SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
#
# SPDX-License-Identifier: MPL-2.0
#
# Stage 3 (attempt 3): validates that the two individually verified RouterBridge
# directions compose into a causally closed loop. Attempts 1 and 2 both stalled
# with last_seq=NONE before any mcu_event reached Python; attempt 2 ruled out
# multi-argument notify() packing as the sole cause by using the packed
# single-argument shape and still stalling identically. This attempt adds a
# blocking readiness handshake — Bridge.call("start_roundtrip", 1) — before the
# MCU is allowed to emit its anchor event, to test whether a boot-order race
# was discarding that anchor. The call reuses the single-argument RPC shape
# already proven by set_led_state, so no new RPC arity is introduced while
# testing this hypothesis. Blink behaviour is preserved unchanged from Stage 2.

from arduino.app_utils import *
import queue
import time

UINT32_MAX = 0xFFFFFFFF
ACK_SENTINEL_16 = 0xFFFF
TARGET_TRIPS = 30             # validated closures required to pass
STALL_TIMEOUT_S = 10.0        # seconds of silence before an explicit STALL failure

# --- Blink, unchanged from Stage 2 ---
led_state = False

# --- Stage 3 validation state ---
event_queue = queue.Queue()   # thread-safe handoff out of the Bridge callback
trips = 0                     # validated closures so far
prev_seq = None               # last accepted sequence number (None until the anchor)
awaiting_ack = None           # sequence number Python most recently acknowledged
verdict = None                # None while running, then "PASS" or "FAIL"
announced = False             # startup line printed once
ack_rpc_samples = []          # blocking ack_event() round-trip times, milliseconds
last_event_at = None          # time.perf_counter() of the last event received


def on_mcu_event(packed):
    """Bridge handler for mcu_event.

    packed carries seq in the high 16 bits and last_ack (or the 0xFFFF
    sentinel) in the low 16 bits — see sketch.ino. Unpacking is arithmetic
    only, not communication, so it stays in the callback; the Bridge
    documentation's warning is against initiating new communication while
    responding to one, and all validation, printing and acknowledgment still
    happen in the app loop, not here.
    """
    seq = (packed >> 16) & 0xFFFF
    ack16 = packed & 0xFFFF
    last_ack = UINT32_MAX if ack16 == ACK_SENTINEL_16 else ack16
    event_queue.put((seq, last_ack))


def handle_event(seq, last_ack):
    global trips, prev_seq, awaiting_ack, verdict

    anchor = prev_seq is None

    # Sequence continuity, validated independently of acknowledgment closure.
    if not anchor and seq != prev_seq + 1:
        verdict = "FAIL"
        print(
            f"STAGE3_ROUNDTRIP_FAIL reason=SEQ_GAP "
            f"expected_seq={prev_seq + 1} received_seq={seq}",
            flush=True,
        )
        return

    prev_seq = seq

    # Acknowledgment closure, validated independently of sequence continuity.
    if anchor:
        pass
    elif last_ack != awaiting_ack:
        verdict = "FAIL"
        print(
            f"STAGE3_ROUNDTRIP_FAIL reason=ACK_MISMATCH "
            f"expected_ack={awaiting_ack} received_ack={last_ack}",
            flush=True,
        )
        return
    else:
        trips += 1

    t0 = time.perf_counter()
    Bridge.call("ack_event", seq)
    ack_rpc_ms = (time.perf_counter() - t0) * 1000.0

    awaiting_ack = seq
    ack_rpc_samples.append(ack_rpc_ms)

    shown = "SENTINEL" if last_ack == UINT32_MAX else last_ack

    print(
        f"RT seq={seq} last_ack={shown} ack_rpc_ms={ack_rpc_ms:.1f} "
        f"trips={trips}/{TARGET_TRIPS}",
        flush=True,
    )

    if trips >= TARGET_TRIPS:
        verdict = "PASS"
        lo = min(ack_rpc_samples)
        hi = max(ack_rpc_samples)
        mean = sum(ack_rpc_samples) / len(ack_rpc_samples)

        print(
            f"STAGE3_ROUNDTRIP_PASS trips={TARGET_TRIPS} gaps=0 "
            f"ack_rpc_ms_min={lo:.1f} mean={mean:.1f} max={hi:.1f}",
            flush=True,
        )


def loop():
    global led_state, announced, verdict, last_event_at

    if not announced:
        announced = True
        print(f"STAGE3_RT_READY target={TARGET_TRIPS}", flush=True)
        Bridge.call("start_roundtrip", True)
        print("STAGE3_START_RPC_OK", flush=True)
        last_event_at = time.perf_counter()

    time.sleep(1)

    # Blink: unchanged from Stage 2.
    led_state = not led_state
    Bridge.call("set_led_state", led_state)

    # Drain whatever the callback queued while call() was blocking.
    # After a verdict, keep draining so the queue cannot grow, but perform
    # no further validation or acknowledgment.
    got_event = False

    while True:
        try:
            seq, last_ack = event_queue.get_nowait()
        except queue.Empty:
            break

        got_event = True

        if verdict is None:
            handle_event(seq, last_ack)

    if got_event:
        last_event_at = time.perf_counter()
    elif verdict is None:
        waited = time.perf_counter() - last_event_at

        if waited > STALL_TIMEOUT_S:
            verdict = "FAIL"
            last_seq = "NONE" if prev_seq is None else prev_seq
            print(
                f"STAGE3_ROUNDTRIP_FAIL reason=STALL "
                f"last_seq={last_seq} waited_s={waited:.1f}",
                flush=True,
            )


Bridge.provide("mcu_event", on_mcu_event)

App.run(user_loop=loop)
