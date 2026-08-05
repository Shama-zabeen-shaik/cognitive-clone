# SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
#
# SPDX-License-Identifier: MPL-2.0
#
# Seventh Sense sensors - unified production firmware, board-side Python.
# Bridges Modulino events to the Windows inference service asynchronously,
# and applies the service's physical feedback commands on the App Lab loop.

import datetime
import json
import queue
import threading
import time
import urllib.error
import urllib.request
import uuid

from arduino.app_utils import App, Bridge

MODULE_NAMES = ["pixels", "buttons", "knob", "distance", "thermo", "buzzer"]
BUTTON_NAMES = {
    0: "button.helpful",
    1: "button.not_helpful",
    2: "button.calibrate_distance",
}

inventory_queue = queue.Queue()
event_queue = queue.Queue()
announced = False
inventory_logged = False

# --- B5-A Step 3: production asynchronous forwarding ---
# All six event types forwarded. Names/units unchanged from Step 2 - this
# step is transport robustness only, not canonical-feature alignment.
# Demo-host address verified from the active Windows Wi-Fi adapter on
# 2026-08-05. Keep the UNO Q on the same LAN; production discovery will
# replace this demo-time LAN target after the hardware path is validated.
WINDOWS_HOST = "192.168.1.81"
WINDOWS_SIGNALS_URL = f"http://{WINDOWS_HOST}:8420/api/v1/signals/batch"
DEVICE_ID = "unoq-01"
FIRMWARE_VERSION = "0.3.1"
BOOT_SESSION_ID = str(uuid.uuid4())
event_sequence = 0

FORWARD_QUEUE_MAXSIZE = 200
FORWARD_BATCH_MAXSIZE = 25
FORWARD_FLUSH_INTERVAL_S = 1.0
FORWARD_REQUEST_TIMEOUT_S = 3.0
FORWARD_MAX_ATTEMPTS = 3
FORWARD_RETRY_BACKOFF_S = (0.5, 1.0)

forward_queue = queue.Queue(maxsize=FORWARD_QUEUE_MAXSIZE)
command_queue = queue.Queue(maxsize=20)
forward_dropped_lock = threading.Lock()
forward_dropped_count = 0
forwarder_started = False


def note_dropped():
    global forward_dropped_count
    with forward_dropped_lock:
        forward_dropped_count += 1


def pop_dropped_count():
    global forward_dropped_count
    with forward_dropped_lock:
        n, forward_dropped_count = forward_dropped_count, 0
    return n


def build_live_signal_event(kind, value):
    """Map an internal reading to the versioned transport envelope.

    Transport names preserve the device-native measurement. The Windows
    service performs the auditable conversion into canonical model units.
    """
    global event_sequence
    event_sequence += 1
    common = {
        "event_id": str(uuid.uuid4()),
        "device_id": DEVICE_ID,
        "device_type": "arduino",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "quality": 1.0,
        "source_mode": "live",
        "metadata": {
            "firmware_version": FIRMWARE_VERSION,
            "boot_session_id": BOOT_SESSION_ID,
            "sequence": event_sequence,
        },
    }
    if kind == "button":
        signal_type = BUTTON_NAMES.get(value, f"button.unknown[{value}]")
        common.update(signal_type=signal_type, value=1.0, unit=None)
        common["metadata"]["button_id"] = value
    elif kind == "knob":
        common.update(signal_type="knob.intensity", value=float(value), unit=None)
    elif kind == "distance":
        common.update(signal_type="distance.mm", value=float(value), unit="mm")
    elif kind == "thermo_temp":
        common.update(signal_type="thermo.celsius", value=value / 100.0, unit="C")
    elif kind == "thermo_humidity":
        common.update(signal_type="thermo.humidity", value=value / 100.0, unit="%RH")
    else:
        return None
    return common


def enqueue_for_forward(kind, value):
    """Called from loop() only. Pure in-memory work - builds the event and
    enqueues it. No I/O, no blocking. Evicts the oldest queued event to
    make room if full; recency matters more than completeness for live
    telemetry. Drops are aggregated and reported by the worker, not
    printed one-by-one here."""
    event = build_live_signal_event(kind, value)
    if event is None:
        return
    try:
        forward_queue.put_nowait(event)
    except queue.Full:
        try:
            forward_queue.get_nowait()
        except queue.Empty:
            pass
        try:
            forward_queue.put_nowait(event)
        except queue.Full:
            pass
        note_dropped()


def is_retryable(exc):
    """URLError (network/timeout/DNS-level) and HTTP 408/429/5xx are
    retryable. Ordinary 4xx (400/401/403/404/409/422/...) are not -
    retrying an identically-malformed request cannot succeed."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (408, 429) or 500 <= exc.code < 600
    return isinstance(exc, urllib.error.URLError)


def send_batch_with_retry(batch):
    """Runs on the worker thread only. Owns all HTTP I/O, retries, and
    backoff for this one batch."""
    body = json.dumps({"events": batch}).encode("utf-8")
    attempt = 1
    while attempt <= FORWARD_MAX_ATTEMPTS:
        req = urllib.request.Request(
            WINDOWS_SIGNALS_URL,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=FORWARD_REQUEST_TIMEOUT_S) as resp:
                resp_body = resp.read().decode("utf-8", errors="replace")
                print(f"B5_FORWARD_BATCH status={resp.status} count={len(batch)} "
                      f"attempt={attempt} body={resp_body}", flush=True)
                try:
                    response_payload = json.loads(resp_body)
                    for command in response_payload.get("commands", []):
                        try:
                            command_queue.put_nowait(command)
                        except queue.Full:
                            try:
                                command_queue.get_nowait()
                                command_queue.put_nowait(command)
                            except queue.Empty:
                                pass
                except (json.JSONDecodeError, AttributeError, TypeError):
                    print("B5_COMMAND_RESPONSE_INVALID", flush=True)
                break
        except (urllib.error.HTTPError, urllib.error.URLError) as exc:
            if not is_retryable(exc):
                detail = (f"status={exc.code}" if isinstance(exc, urllib.error.HTTPError)
                          else f"reason={exc.reason}")
                print(f"B5_FORWARD_BATCH_REJECTED count={len(batch)} {detail}", flush=True)
                break
            detail = (f"status={exc.code}" if isinstance(exc, urllib.error.HTTPError)
                      else f"reason={exc.reason}")
            print(f"B5_FORWARD_BATCH error retryable=True {detail} "
                  f"attempt={attempt} count={len(batch)}", flush=True)
            if attempt < FORWARD_MAX_ATTEMPTS:
                time.sleep(FORWARD_RETRY_BACKOFF_S[attempt - 1])
            else:
                print(f"B5_FORWARD_BATCH_DROPPED count={len(batch)} "
                      f"after={FORWARD_MAX_ATTEMPTS}_attempts", flush=True)
        attempt += 1

    dropped = pop_dropped_count()
    if dropped:
        print(f"B5_FORWARD_QUEUE_DROPPED total={dropped}", flush=True)


def forwarder_worker():
    """Background daemon thread. Owns batching, retries, backoff, and all
    HTTP POST activity. Never touches Bridge, sketch, or event_queue -
    only ever consumes forward_queue.

    Daemon thread: no verified App Lab shutdown hook was found for
    App.run(), so none is invented here. On Stop, this thread is killed
    abruptly along with the process - anything still queued or mid-request
    at that moment is lost, not gracefully drained. Documented, not hidden.
    """
    while True:
        try:
            first = forward_queue.get()  # block indefinitely for the first event
        except queue.Empty:
            continue  # defensive only - a blocking get() never raises Empty

        batch = [first]
        deadline = time.monotonic() + FORWARD_FLUSH_INTERVAL_S

        while len(batch) < FORWARD_BATCH_MAXSIZE:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                batch.append(forward_queue.get(timeout=remaining))
            except queue.Empty:
                break

        send_batch_with_retry(batch)


def on_module_inventory(bitmask):
    """Bridge handler for module_inventory.

    Deliberately does nothing but enqueue. All logging happens in the app
    loop, not here.
    """
    inventory_queue.put(bitmask)


def on_button_event(button_id):
    """Bridge handler for button_event. Enqueue only."""
    event_queue.put(("button", button_id))


def on_knob_event(intensity):
    """Bridge handler for knob_event. Enqueue only."""
    event_queue.put(("knob", intensity))


def on_distance_event(mm):
    """Bridge handler for distance_event. Enqueue only."""
    event_queue.put(("distance", mm))


def on_thermo_temp_event(centidegrees_c):
    """Bridge handler for thermo_temp_event. Enqueue only."""
    event_queue.put(("thermo_temp", centidegrees_c))


def on_thermo_humidity_event(centipercent):
    """Bridge handler for thermo_humidity_event. Enqueue only."""
    event_queue.put(("thermo_humidity", centipercent))


def loop():
    global announced, inventory_logged, forwarder_started

    if not announced:
        announced = True
        Bridge.call("start_stream", 1)
        print("SEVENTHSENSE_START_RPC_OK", flush=True)

    if not inventory_logged:
        try:
            bitmask = inventory_queue.get_nowait()
        except queue.Empty:
            return

        found = [MODULE_NAMES[i] for i in range(6) if bitmask & (1 << i)]
        missing = [MODULE_NAMES[i] for i in range(6) if not (bitmask & (1 << i))]

        print(f"MODULE_INVENTORY bitmask={bitmask:#04x}", flush=True)
        print(f"MODULE_INVENTORY found={','.join(found) if found else 'none'}", flush=True)
        print(f"MODULE_INVENTORY missing={','.join(missing) if missing else 'none'}", flush=True)
        inventory_logged = True

    # Worker starts only once inventory_logged is True - after board
    # initialization is fully complete - not immediately after the
    # readiness handshake. Keeps startup deterministic.
    if inventory_logged and not forwarder_started:
        forwarder_started = True
        threading.Thread(target=forwarder_worker, daemon=True).start()

    # RouterBridge is called only from App Lab's main loop. The network
    # worker merely queues commands, keeping the bridge thread-safe.
    while True:
        try:
            command = command_queue.get_nowait()
        except queue.Empty:
            break
        name = command.get("name") if isinstance(command, dict) else None
        value = command.get("value", 0) if isinstance(command, dict) else 0
        if name == "pixels_state":
            Bridge.call("pixels_state", int(value))
            print(f"B5_COMMAND_APPLIED pixels_state={int(value)}", flush=True)
        elif name == "buzzer_once":
            Bridge.call("buzzer_once", 0)
            print("B5_COMMAND_APPLIED buzzer_once", flush=True)
        elif name == "buzzer_pattern":
            Bridge.call("buzzer_pattern", int(value))
            print(f"B5_COMMAND_APPLIED buzzer_pattern={int(value)}", flush=True)
        elif name == "outputs_clear":
            Bridge.call("outputs_clear", 0)
            print("B5_COMMAND_APPLIED outputs_clear", flush=True)
        else:
            print(f"B5_COMMAND_IGNORED name={name}", flush=True)

    while True:
        try:
            kind, value = event_queue.get_nowait()
        except queue.Empty:
            break

        if kind == "button":
            name = BUTTON_NAMES.get(value, f"button.unknown[{value}]")
            print(f"EVENT {name}", flush=True)
            enqueue_for_forward("button", value)
        elif kind == "knob":
            print(f"EVENT knob.intensity={value}", flush=True)
            enqueue_for_forward("knob", value)
        elif kind == "distance":
            print(f"EVENT distance.mm={value}", flush=True)
            enqueue_for_forward("distance", value)
        elif kind == "thermo_temp":
            print(f"EVENT thermo.celsius={value / 100.0:.2f}", flush=True)
            enqueue_for_forward("thermo_temp", value)
        elif kind == "thermo_humidity":
            print(f"EVENT thermo.humidity={value / 100.0:.2f}", flush=True)
            enqueue_for_forward("thermo_humidity", value)


Bridge.provide("module_inventory", on_module_inventory)
Bridge.provide("button_event", on_button_event)
Bridge.provide("knob_event", on_knob_event)
Bridge.provide("distance_event", on_distance_event)
Bridge.provide("thermo_temp_event", on_thermo_temp_event)
Bridge.provide("thermo_humidity_event", on_thermo_humidity_event)

App.run(user_loop=loop)
