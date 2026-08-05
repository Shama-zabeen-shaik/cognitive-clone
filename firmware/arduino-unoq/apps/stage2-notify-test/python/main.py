# SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
#
# SPDX-License-Identifier: MPL-2.0

# SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
#
# SPDX-License-Identifier: MPL-2.0
#
# Stage 2: validates STM32 -> Python notify() delivery. Derived from the
# official Blink RouterBridge example. Blink behaviour is unchanged; the tick
# validation is purely additive.

from arduino.app_utils import *
import queue
import time

# --- Blink, unchanged from the baseline ---
led_state = False

# --- Stage 2 validation state ---
TARGET_COUNT = 60             # consecutive ticks required to pass

tick_queue = queue.Queue()    # thread-safe handoff out of the Bridge callback
received = 0                  # consecutive valid ticks so far
previous = None               # last accepted counter value
verdict = None                # None while running, then "PASS" or "FAIL"
announced = False             # startup line printed once


def on_mcu_tick(counter):
    """Bridge handler for mcu_tick.

    Deliberately does nothing but enqueue. No validation, no printing: the
    Bridge documentation warns against initiating work while responding to a
    message, so every decision happens in the app loop instead.
    """
    tick_queue.put(counter)


def check_tick(counter):
    global received, previous, verdict

    if previous is None:
        # Anchor on the first value seen. The MCU may have been counting
        # before this app started, so the initial value is not predictable.
        previous = counter
        received = 1
        print(f"MCU_TICK counter={counter} consecutive={received}/{TARGET_COUNT} anchor=true",
              flush=True)
        return

    expected = previous + 1
    if counter != expected:
        verdict = "FAIL"
        print(f"STAGE2_NOTIFY_FAIL expected={expected} received={counter}", flush=True)
        return

    previous = counter
    received += 1
    print(f"MCU_TICK counter={counter} consecutive={received}/{TARGET_COUNT}", flush=True)

    if received >= TARGET_COUNT:
        verdict = "PASS"
        print(f"STAGE2_NOTIFY_PASS consecutive={TARGET_COUNT} gaps=0", flush=True)


def loop():
    global led_state, announced

    if not announced:
        announced = True
        print(f"STAGE2_NOTIFY_READY target={TARGET_COUNT}", flush=True)

    time.sleep(1)

    # Blink: unchanged from the baseline.
    led_state = not led_state
    Bridge.call("set_led_state", led_state)

    # Drain whatever the callback queued while call() was blocking.
    # Values are still drained after a verdict so the queue cannot grow.
    while True:
        try:
            counter = tick_queue.get_nowait()
        except queue.Empty:
            break
        if verdict is None:
            check_tick(counter)


Bridge.provide("mcu_tick", on_mcu_tick)

App.run(user_loop=loop)