// SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
//
// SPDX-License-Identifier: MPL-2.0
//
// Stage 2: adds MCU -> Python event emission to the Blink RouterBridge
// reference. Blink behaviour is unchanged; set_led_state is untouched.

#include "Arduino_RouterBridge.h"

static const uint32_t TICK_INTERVAL_MS = 1000;

static uint32_t tick_counter = 0;
static uint32_t last_tick_ms = 0;

void setup() {
    pinMode(LED_BUILTIN, OUTPUT);

    Bridge.begin();
    Bridge.provide("set_led_state", set_led_state);
}

void loop() {
    // Unsigned subtraction remains valid across millis() rollover.
    uint32_t now = millis();

    if (now - last_tick_ms >= TICK_INTERVAL_MS) {
        last_tick_ms = now;

        // One-way MCU -> Python event.
        // This is emitted from loop(), not from an RPC callback.
        Bridge.notify("mcu_tick", tick_counter);
        tick_counter++;
    }
}

void set_led_state(bool state) {
    // LOW means the onboard LED is ON.
    digitalWrite(LED_BUILTIN, state ? LOW : HIGH);
}