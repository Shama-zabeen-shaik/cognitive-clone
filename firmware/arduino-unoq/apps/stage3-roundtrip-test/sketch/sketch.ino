// SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
//
// SPDX-License-Identifier: MPL-2.0
//
// Stage 3 (attempt 3): closes the RouterBridge loop with an acknowledgment-gated
// state machine, using the packed single-argument Bridge.notify() proven safe
// against multi-argument delivery in attempt 2, plus a readiness handshake to
// close a suspected boot-order race. Attempts 1 and 2 both stalled with
// last_seq=NONE: no mcu_event ever reached Python. The leading hypothesis is
// that the MCU's single fire-and-forget anchor notification could be emitted
// before Python's Bridge.provide("mcu_event", ...) handler was registered and
// running, after which the acknowledgment gate closes permanently with no ack
// ever possible. This attempt withholds the anchor until Python explicitly
// signals readiness via a blocking start_roundtrip call, using the same
// single-argument RPC shape already proven by ack_event — no new RPC arity is
// introduced while testing this hypothesis. Blink behaviour is unchanged from
// Stage 2; set_led_state remains the sole writer of LED_BUILTIN.

#include "Arduino_RouterBridge.h"

static const uint32_t MIN_INTERVAL_MS = 1000;
static const uint32_t ACK_SENTINEL_16 = 0xFFFFu;

static uint32_t event_seq = 0;
static uint32_t last_ack = UINT32_MAX;   // sentinel: no event has been acknowledged yet
static uint32_t last_emit_ms = 0;
static bool awaiting_ack = false;
static bool started = false;             // released only after Python's readiness call

void setup() {
    pinMode(LED_BUILTIN, OUTPUT);

    Bridge.begin();

    Bridge.provide("set_led_state", set_led_state);
    Bridge.provide_safe("ack_event", ack_event);
    Bridge.provide_safe("start_roundtrip", start_roundtrip);
}

void loop() {
    // Unsigned subtraction remains valid across millis() rollover.
    uint32_t now = millis();

    if (started && !awaiting_ack && (now - last_emit_ms >= MIN_INTERVAL_MS)) {
        // seq and last_ack packed into one uint32_t, 16 bits each: seq in the
        // high half, last_ack (or the 0xFFFF sentinel) in the low half. This
        // is the single-argument notify() shape Stage 2 already proved, and
        // attempt 2 confirmed it unchanged the STALL, so it is kept as-is
        // here while the readiness handshake is tested in isolation.
        uint32_t ack16 = (last_ack == UINT32_MAX) ? ACK_SENTINEL_16 : (last_ack & 0xFFFFu);
        uint32_t packed = ((event_seq & 0xFFFFu) << 16) | ack16;

        Bridge.notify("mcu_event", packed);
        last_emit_ms = now;
        event_seq++;
        awaiting_ack = true;   // gate closed until ack_event releases it
    }
}

void set_led_state(bool state) {
    // LOW means the onboard LED is ON. Unchanged from Stage 2.
    digitalWrite(LED_BUILTIN, state ? LOW : HIGH);
}

void ack_event(int32_t seq) {
    // provide_safe: runs in the main loop() context. Stores the acknowledged
    // sequence and releases the emission gate. No hardware writes, no
    // logging, no nested Bridge.call()/notify() — state update only.
    last_ack = seq;
    awaiting_ack = false;
}

void start_roundtrip(bool start) {
    started = start;
}
