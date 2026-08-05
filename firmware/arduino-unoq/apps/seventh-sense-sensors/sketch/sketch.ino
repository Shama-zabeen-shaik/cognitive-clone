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
// The sketch keeps sensing and feedback non-blocking: all three buttons are
// edge-triggered, distance is filtered, and Pixels/Buzzer animations advance
// from loop() without delay().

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
bool button_prev_pressed[3] = { false, false, false };
uint32_t button_last_event_ms[3] = { 0, 0, 0 };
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
static const int32_t THERMO_TEMP_DEADBAND_CENTI = 50;       // 0.5 C
static const int32_t THERMO_HUMIDITY_DEADBAND_CENTI = 100;  // 1.0 %RH
int32_t thermo_temp_last_emitted = INT32_MIN;      // sentinel
int32_t thermo_humidity_last_emitted = INT32_MIN;  // sentinel
uint32_t thermo_last_poll_ms = 0;

static const uint32_t PIXELS_FRAME_INTERVAL_MS = 50;
uint32_t pixels_last_frame_ms = 0;
bool pixels_state_dirty = true;

enum PixelState {
    STATE_CALM        = 0,
    STATE_LOAD_RISING = 1,
    STATE_OVERLOAD    = 2,
    STATE_FOCUS       = 3,
    STATE_BREATHING   = 4,
    STATE_OFF         = 5
};

enum BuzzerPattern {
    BUZZER_INVITE   = 0,
    BUZZER_COMPLETE = 1,
    BUZZER_CONFIRM  = 2
};

// Start with a reassuring ambient presence. Backend commands can still
// transition this to focus, breathing, overload, or off after startup.
int32_t current_pixel_state = STATE_CALM;
int32_t current_buzzer_pattern = -1;
uint8_t current_buzzer_step = 0;
uint32_t buzzer_step_started_ms = 0;

static int32_t median_of_3(int32_t a, int32_t b, int32_t c) {
    if (a > b) { int32_t t = a; a = b; b = t; }
    if (b > c) { int32_t t = b; b = c; c = t; }
    if (a > b) { int32_t t = a; a = b; b = t; }
    return b;
}

void set_all_pixels(uint8_t r, uint8_t g, uint8_t b, uint8_t brightness) {
    for (int i = 0; i < 8; i++) {
        pixels.set(i, r, g, b, brightness);
    }
    pixels.show();
}

static uint8_t triangle_brightness(uint32_t elapsed_ms, uint32_t rise_ms, uint32_t fall_ms,
                                   uint8_t low, uint8_t high) {
    const uint32_t period = rise_ms + fall_ms;
    const uint32_t phase = elapsed_ms % period;
    const uint32_t range = high - low;
    if (phase < rise_ms) {
        return low + (uint8_t)((range * phase) / rise_ms);
    }
    return high - (uint8_t)((range * (phase - rise_ms)) / fall_ms);
}

void update_pixels(uint32_t now) {
    if (!found[BIT_PIXELS]) return;
    const bool animated = current_pixel_state == STATE_LOAD_RISING ||
        current_pixel_state == STATE_OVERLOAD || current_pixel_state == STATE_BREATHING;
    if (!pixels_state_dirty && !animated) return;
    if (animated && now - pixels_last_frame_ms < PIXELS_FRAME_INTERVAL_MS) return;
    pixels_last_frame_ms = now;

    switch (current_pixel_state) {
        case STATE_CALM:
            set_all_pixels(255, 210, 155, 10); // visible, soft warm white
            break;
        case STATE_LOAD_RISING: {
            uint8_t level = triangle_brightness(now, 3000, 3000, 3, 13);
            set_all_pixels(255, 150, 45, level);  // slow, soft amber
            break;
        }
        case STATE_OVERLOAD: {
            uint8_t level = triangle_brightness(now, 2500, 3500, 5, 17);
            set_all_pixels(255, 115, 35, level);  // amber, never alarm-red
            break;
        }
        case STATE_FOCUS:
            set_all_pixels(55, 175, 160, 7);  // low-intensity teal
            break;
        case STATE_BREATHING: {
            // 4-second inhale / 6-second exhale. The LEDs pace the exercise;
            // there is deliberately no beep on every breath.
            uint8_t level = triangle_brightness(now, 4000, 6000, 3, 18);
            set_all_pixels(75, 145, 210, level);
            break;
        }
        case STATE_OFF:
        default:
            pixels.clear();
            pixels.show();
            break;
    }
    pixels_state_dirty = false;
}

void update_buzzer(uint32_t now) {
    if (!found[BIT_BUZZER] || current_buzzer_pattern < 0) return;

    if (current_buzzer_step == 0) {
        if (current_buzzer_pattern == BUZZER_COMPLETE) {
            buzzer.tone(659, 110);
        } else if (current_buzzer_pattern == BUZZER_CONFIRM) {
            buzzer.tone(440, 90);
        } else {
            buzzer.tone(523, 110);
        }
        buzzer_step_started_ms = now;
        current_buzzer_step = 1;
        return;
    }

    if (current_buzzer_pattern == BUZZER_COMPLETE && current_buzzer_step == 1 &&
        now - buzzer_step_started_ms >= 220) {
        buzzer.tone(523, 140);  // quiet descending completion interval
        current_buzzer_step = 2;
        buzzer_step_started_ms = now;
        return;
    }

    const uint32_t finish_after = current_buzzer_pattern == BUZZER_COMPLETE ? 180 : 140;
    if (now - buzzer_step_started_ms >= finish_after) {
        current_buzzer_pattern = -1;
        current_buzzer_step = 0;
    }
}

void start_stream(int32_t ignored);
void pixels_state(int32_t state_code);
void buzzer_pattern(int32_t pattern_code);
void buzzer_once(int32_t ignored);
void outputs_clear(int32_t ignored);

void setup() {
    pinMode(LED_BUILTIN, OUTPUT);
    digitalWrite(LED_BUILTIN, HIGH);   // off (inverted logic: LOW = on, per Stage 1)

    Bridge.begin();
    Bridge.provide_safe("start_stream", start_stream);
    Bridge.provide_safe("pixels_state", pixels_state);
    Bridge.provide_safe("buzzer_pattern", buzzer_pattern);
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

    if (found[BIT_BUTTONS]) {
        uint32_t now = millis();

        if (now - button_last_poll_ms >= BUTTON_POLL_INTERVAL_MS) {
            button_last_poll_ms = now;
            buttons.update();

            for (int i = 0; i < 3; i++) {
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

            if (thermo_temp_last_emitted == INT32_MIN ||
                abs(temp_centi - thermo_temp_last_emitted) >= THERMO_TEMP_DEADBAND_CENTI) {
                Bridge.notify("thermo_temp_event", temp_centi);
                thermo_temp_last_emitted = temp_centi;
            }

            if (thermo_humidity_last_emitted == INT32_MIN ||
                abs(humidity_centi - thermo_humidity_last_emitted) >= THERMO_HUMIDITY_DEADBAND_CENTI) {
                Bridge.notify("thermo_humidity_event", humidity_centi);
                thermo_humidity_last_emitted = humidity_centi;
            }
        }
    }

    const uint32_t output_now = millis();
    update_pixels(output_now);
    update_buzzer(output_now);
}

void start_stream(int32_t ignored) {
    // provide_safe: runs in the main loop() context. Releases the inventory
    // report; reuses the single-argument dummy-int RPC shape already proven
    // in Stage 3 (start_roundtrip), not an untested zero-argument call. No
    // hardware writes, no logging, no nested Bridge.call()/notify().
    (void)ignored;
    streaming = true;
}

void pixels_state(int32_t state_code) {
    // provide_safe: runs in the main loop() context. Touches Modulino
    // Pixels directly, per the standing rule that anything touching
    // Arduino/Modulino APIs uses provide_safe(), not provide(). No nested
    // Bridge.call()/notify(), no logging.
    if (!found[BIT_PIXELS]) return;

    current_pixel_state = (state_code >= STATE_CALM && state_code <= STATE_OFF)
        ? state_code
        : STATE_OFF;
    pixels_state_dirty = true;
}

void buzzer_pattern(int32_t pattern_code) {
    if (!found[BIT_BUZZER]) return;
    if (pattern_code < BUZZER_INVITE || pattern_code > BUZZER_CONFIRM) return;
    current_buzzer_pattern = pattern_code;
    current_buzzer_step = 0;
    buzzer_step_started_ms = 0;
}

void buzzer_once(int32_t ignored) {
    // provide_safe. tone() confirmed non-blocking from source - writes an
    // I2C command, the module's own hardware handles playback timing.
    (void)ignored;
    buzzer_pattern(BUZZER_INVITE);  // backwards-compatible command
}

void outputs_clear(int32_t ignored) {
    // provide_safe.
    (void)ignored;
    if (found[BIT_PIXELS]) {
        pixels.clear();
        pixels.show();
    }
    if (found[BIT_BUZZER]) {
        buzzer.noTone();
    }
    current_pixel_state = STATE_OFF;
    pixels_state_dirty = false;
    current_buzzer_pattern = -1;
    current_buzzer_step = 0;
}
