// SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
//
// SPDX-License-Identifier: MPL-2.0
//
// Seventh Sense sensors - unified production firmware. Initializes Modulino
// once, then each of the six confirmed modules independently, tracking
// which were actually found. Reports the result as a single bitmask, gated
// behind the same readiness handshake proven in Stage 3 (single-argument
// dummy int, reusing start_roundtrip's shape), so nothing is emitted before
// Python is listening.
//
// Inputs are shaped on the MCU before crossing RouterBridge. Outputs are
// non-blocking: guided breathing runs as a 4-second inhale / 6-second exhale
// light pulse while telemetry continues to stream.

#include "Arduino_RouterBridge.h"
#include <Arduino_Modulino.h>
#include <math.h>

static const uint8_t BIT_PIXELS   = 0;
static const uint8_t BIT_BUTTONS  = 1;
static const uint8_t BIT_KNOB     = 2;
static const uint8_t BIT_DISTANCE = 3;
static const uint8_t BIT_THERMO   = 4;
static const uint8_t BIT_BUZZER   = 5;

ModulinoPixels pixels;
ModulinoButtons buttons;
ModulinoKnob knob;
ModulinoDistance distance;
ModulinoThermo thermo;
ModulinoBuzzer buzzer;

bool found[6] = { false, false, false, false, false, false };
int32_t inventory_bitmask = 0;

bool streaming = false;
bool inventory_sent = false;

static const uint32_t BUTTON_POLL_INTERVAL_MS = 20;
static const uint32_t BUTTON_DEBOUNCE_MS = 50;
bool button_prev_pressed[2] = { false, false };
uint32_t button_last_event_ms[2] = { 0, 0 };
uint32_t button_last_poll_ms = 0;

static const uint32_t KNOB_POLL_INTERVAL_MS = 100;
int16_t knob_last_emitted = -1;   // sentinel: nothing emitted yet
uint32_t knob_last_poll_ms = 0;

static const uint32_t DISTANCE_POLL_INTERVAL_MS = 500;
// Deadband justified from bench data: at-rest raw readings oscillated
// 530-595 mm (65 mm peak-to-peak). 80 mm gives ~15 mm margin above that
// full observed noise band, so idle noise alone cannot cross it, while
// staying far below the hundreds-of-mm scale of an actual presence change.
static const int32_t  DISTANCE_DEADBAND_MM = 80;
static const uint32_t DISTANCE_HEARTBEAT_MS = 10000;   // periodic update even when stable

int32_t distance_samples[3] = { 0, 0, 0 };
uint8_t distance_sample_count = 0;   // caps at 3
uint8_t distance_sample_idx = 0;     // next slot to write (circular)

int32_t distance_last_emitted_mm = -1;   // sentinel: nothing emitted yet
uint32_t distance_last_poll_ms = 0;
uint32_t distance_last_emit_ms = 0;

static const uint32_t THERMO_POLL_INTERVAL_MS = 5000;
static const uint32_t THERMO_HEARTBEAT_MS = 15000;
static const int32_t THERMO_TEMP_DEADBAND_CENTI = 50;       // 0.5 C
static const int32_t THERMO_HUMIDITY_DEADBAND_CENTI = 100;  // 1.0 %RH
int32_t thermo_temp_last_emitted = INT32_MIN;      // sentinel
int32_t thermo_humidity_last_emitted = INT32_MIN;  // sentinel
uint32_t thermo_last_poll_ms = 0;
uint32_t thermo_last_emit_ms = 0;

static const uint8_t PIXELS_BRIGHTNESS = 20;
static const uint8_t PIXELS_BREATHING_MIN_BRIGHTNESS = 3;
static const uint32_t PIXELS_ANIMATION_INTERVAL_MS = 50;
static const uint32_t BREATHING_INHALE_MS = 4000;
static const uint32_t BREATHING_EXHALE_MS = 6000;
static const uint32_t BREATHING_CYCLE_MS = BREATHING_INHALE_MS + BREATHING_EXHALE_MS;

static const size_t BUZZER_FREQ_HZ = 440;
static const size_t BUZZER_DURATION_MS = 150;

enum PixelState {
    STATE_CALM        = 0,
    STATE_LOAD_RISING = 1,
    STATE_OVERLOAD    = 2,
    STATE_FOCUS       = 3,
    STATE_BREATHING   = 4,
    STATE_OFF         = 5
};

PixelState active_pixel_state = STATE_OFF;
uint32_t breathing_started_ms = 0;
uint32_t pixel_last_animation_ms = 0;

static int32_t median_of_3(int32_t a, int32_t b, int32_t c) {
    if (a > b) { int32_t t = a; a = b; b = t; }
    if (b > c) { int32_t t = b; b = c; c = t; }
    if (a > b) { int32_t t = a; a = b; b = t; }
    return b;
}

void set_all_pixels(uint8_t r, uint8_t g, uint8_t b, uint8_t brightness = PIXELS_BRIGHTNESS) {
    for (int i = 0; i < 8; i++) {
        pixels.set(i, r, g, b, brightness);
    }
    pixels.show();
}

void render_breathing_pixels(uint32_t now) {
    uint32_t cycle_ms = (now - breathing_started_ms) % BREATHING_CYCLE_MS;
    float level;
    if (cycle_ms < BREATHING_INHALE_MS) {
        level = (float)cycle_ms / (float)BREATHING_INHALE_MS;
    } else {
        level = 1.0f - ((float)(cycle_ms - BREATHING_INHALE_MS) / (float)BREATHING_EXHALE_MS);
    }

    // Smoothstep avoids a visible jump at the inhale/exhale boundary.
    float eased = level * level * (3.0f - 2.0f * level);
    uint8_t brightness = PIXELS_BREATHING_MIN_BRIGHTNESS +
        (uint8_t)roundf(eased * (PIXELS_BRIGHTNESS - PIXELS_BREATHING_MIN_BRIGHTNESS));
    set_all_pixels(0, 145, 255, brightness);
}

void render_static_pixel_state() {
    switch (active_pixel_state) {
        case STATE_CALM:        set_all_pixels(0, 255, 0);   break;
        case STATE_LOAD_RISING: set_all_pixels(255, 255, 0); break;
        case STATE_OVERLOAD:    set_all_pixels(255, 0, 0);   break;
        case STATE_FOCUS:       set_all_pixels(170, 0, 255); break;
        case STATE_OFF:
        default:
            pixels.clear();
            pixels.show();
            break;
    }
}

void start_stream(int32_t ignored);
void pixels_state(int32_t state_code);
void buzzer_once(int32_t ignored);
void outputs_clear(int32_t ignored);

void setup() {
    pinMode(LED_BUILTIN, OUTPUT);
    digitalWrite(LED_BUILTIN, HIGH);   // off (inverted logic: LOW = on, per Stage 1)

    Bridge.begin();
    Bridge.provide_safe("start_stream", start_stream);
    Bridge.provide_safe("pixels_state", pixels_state);
    Bridge.provide_safe("buzzer_once", buzzer_once);
    Bridge.provide_safe("outputs_clear", outputs_clear);

    Modulino.begin();                  // must run before any per-module begin()

    found[BIT_PIXELS]   = pixels.begin();
    found[BIT_BUTTONS]  = buttons.begin();
    found[BIT_KNOB]     = knob.begin();
    found[BIT_DISTANCE] = distance.begin();
    found[BIT_THERMO]   = thermo.begin();
    found[BIT_BUZZER]   = buzzer.begin();

    if (found[BIT_KNOB]) {
        // Seed tracking state from whatever position the knob is already
        // in - no set(), no forced reset. Whether the module's own counter
        // persists across an app restart is unverified either way; this
        // just avoids asserting an opinion neither confirmed by hardware
        // nor requested as product behavior.
        int16_t raw = knob.get();
        int16_t clamped = raw;
        if (clamped < 0)   clamped = 0;
        if (clamped > 100) clamped = 100;
        knob_last_emitted = clamped;
    }

    // A module returning false does not stop initialization of the others.
    // loop() only ever acts on the resulting bitmask.
    for (int i = 0; i < 6; i++) {
        if (found[i]) {
            inventory_bitmask |= (1 << i);
        }
    }
}

void loop() {
    if (!streaming) {
        return;   // nothing emitted until Python signals readiness
    }

    if (!inventory_sent) {
        Bridge.notify("module_inventory", inventory_bitmask);
        inventory_sent = true;
    }

    if (found[BIT_PIXELS] && active_pixel_state == STATE_BREATHING) {
        uint32_t now = millis();
        if (now - pixel_last_animation_ms >= PIXELS_ANIMATION_INTERVAL_MS) {
            pixel_last_animation_ms = now;
            render_breathing_pixels(now);
        }
    }

    if (found[BIT_BUTTONS]) {
        uint32_t now = millis();

        if (now - button_last_poll_ms >= BUTTON_POLL_INTERVAL_MS) {
            button_last_poll_ms = now;
            buttons.update();

            for (int i = 0; i < 2; i++) {
                // isPressed() polarity assumed HIGH = pressed, per typical
                // library convention; not independently verified beyond
                // the documented signature. Wrong polarity shows up
                // immediately as a button that never fires, or fires when
                // not pressed - easy to invert once observed.
                bool pressed = (buttons.isPressed(i) == HIGH);

                if (pressed &&
                    !button_prev_pressed[i] &&
                    now - button_last_event_ms[i] >= BUTTON_DEBOUNCE_MS) {
                    Bridge.notify("button_event", (int32_t)i);
                    button_last_event_ms[i] = now;
                }

                button_prev_pressed[i] = pressed;
            }
        }
    }

    if (found[BIT_KNOB]) {
        uint32_t now = millis();
        if (now - knob_last_poll_ms >= KNOB_POLL_INTERVAL_MS) {
            knob_last_poll_ms = now;

            int16_t raw = knob.get();
            int16_t clamped = raw;
            if (clamped < 0)   clamped = 0;
            if (clamped > 100) clamped = 100;

            if (clamped != knob_last_emitted) {
                Bridge.notify("knob_event", (int32_t)clamped);
                knob_last_emitted = clamped;
            }
        }
    }

    if (found[BIT_DISTANCE]) {
        uint32_t now = millis();
        if (now - distance_last_poll_ms >= DISTANCE_POLL_INTERVAL_MS) {
            distance_last_poll_ms = now;

            if (distance.available()) {
                int32_t raw_mm = (int32_t)roundf(distance.get());

                distance_samples[distance_sample_idx] = raw_mm;
                distance_sample_idx = (distance_sample_idx + 1) % 3;
                if (distance_sample_count < 3) {
                    distance_sample_count++;
                }

                // Median-of-3 rejects single-sample noise spikes; falls
                // back to the raw reading until 3 samples have accumulated.
                int32_t filtered_mm = (distance_sample_count < 3)
                    ? raw_mm
                    : median_of_3(distance_samples[0], distance_samples[1], distance_samples[2]);

                bool changed_enough = (distance_last_emitted_mm < 0) ||
                    (abs(filtered_mm - distance_last_emitted_mm) >= DISTANCE_DEADBAND_MM);
                bool heartbeat_due = (now - distance_last_emit_ms >= DISTANCE_HEARTBEAT_MS);

                if (changed_enough || heartbeat_due) {
                    Bridge.notify("distance_event", filtered_mm);
                    distance_last_emitted_mm = filtered_mm;
                    distance_last_emit_ms = now;
                }
            }
            // available() == false: no valid reading this cycle - skip
            // entirely (no sample added to the filter, no emission, no
            // heartbeat check) rather than inject a stale/invalid value.
        }
    }

    if (found[BIT_THERMO]) {
        uint32_t now = millis();
        if (now - thermo_last_poll_ms >= THERMO_POLL_INTERVAL_MS) {
            thermo_last_poll_ms = now;

            int32_t temp_centi = (int32_t)roundf(thermo.getTemperature() * 100.0f);
            int32_t humidity_centi = (int32_t)roundf(thermo.getHumidity() * 100.0f);
            bool heartbeat_due = (now - thermo_last_emit_ms >= THERMO_HEARTBEAT_MS);

            if (thermo_temp_last_emitted == INT32_MIN ||
                abs(temp_centi - thermo_temp_last_emitted) >= THERMO_TEMP_DEADBAND_CENTI ||
                heartbeat_due) {
                Bridge.notify("thermo_temp_event", temp_centi);
                thermo_temp_last_emitted = temp_centi;
            }

            if (thermo_humidity_last_emitted == INT32_MIN ||
                abs(humidity_centi - thermo_humidity_last_emitted) >= THERMO_HUMIDITY_DEADBAND_CENTI ||
                heartbeat_due) {
                Bridge.notify("thermo_humidity_event", humidity_centi);
                thermo_humidity_last_emitted = humidity_centi;
            }

            if (heartbeat_due) {
                thermo_last_emit_ms = now;
            }
        }
    }
}

void start_stream(int32_t ignored) {
    // provide_safe: runs in the main loop() context. Releases the inventory
    // report; reuses the single-argument dummy-int RPC shape already proven
    // in Stage 3 (start_roundtrip), not an untested zero-argument call. No
    // hardware writes, no logging, no nested Bridge.call()/notify().
    (void)ignored;
    // Python may restart independently after a Linux reboot or container
    // recovery. Re-announce the inventory so the new process can finish its
    // readiness handshake and start telemetry/command workers.
    inventory_sent = false;
    streaming = true;
}

void pixels_state(int32_t state_code) {
    // provide_safe: runs in the main loop() context. Touches Modulino
    // Pixels directly, per the standing rule that anything touching
    // Arduino/Modulino APIs uses provide_safe(), not provide(). No nested
    // Bridge.call()/notify(), no logging.
    if (!found[BIT_PIXELS]) return;

    if (state_code < STATE_CALM || state_code > STATE_OFF) {
        state_code = STATE_OFF;
    }
    active_pixel_state = (PixelState)state_code;
    if (active_pixel_state == STATE_BREATHING) {
        breathing_started_ms = millis();
        pixel_last_animation_ms = breathing_started_ms;
        render_breathing_pixels(breathing_started_ms);
    } else {
        render_static_pixel_state();
    }
}

void buzzer_once(int32_t ignored) {
    // provide_safe. tone() confirmed non-blocking from source - writes an
    // I2C command, the module's own hardware handles playback timing.
    (void)ignored;
    if (!found[BIT_BUZZER]) return;
    buzzer.tone(BUZZER_FREQ_HZ, BUZZER_DURATION_MS);
}

void outputs_clear(int32_t ignored) {
    // provide_safe.
    (void)ignored;
    active_pixel_state = STATE_OFF;
    if (found[BIT_PIXELS]) {
        pixels.clear();
        pixels.show();
    }
    if (found[BIT_BUZZER]) {
        buzzer.noTone();
    }
}
