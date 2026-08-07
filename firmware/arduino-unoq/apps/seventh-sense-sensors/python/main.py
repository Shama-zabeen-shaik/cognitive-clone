# SPDX-FileCopyrightText: Copyright (C) Arduino s.r.l. and/or its affiliated companies
#
# SPDX-License-Identifier: MPL-2.0
#
# Seventh Sense sensors - unified production firmware, board-side Python.
# Sends the readiness handshake, forwards bounded sensor events to the local
# Windows fusion service, and accepts local output commands. RouterBridge calls
# remain on the App loop thread; network handlers only enqueue work.

from arduino.app_utils import *
import queue
import threading
import time
import json
import uuid
import datetime
import urllib.request
import urllib.error
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODULE_NAMES = ["pixels", "buttons", "knob", "distance", "thermo", "buzzer"]
BUTTON_NAMES = {0: "button.helpful", 1: "button.not_helpful"}

inventory_queue = queue.Queue()
event_queue = queue.Queue()
command_queue = queue.Queue(maxsize=32)
announced = False
inventory_logged = False
command_server_started = False
command_poller_started = False

# Hardware-facing names/units stay stable here. The Windows fusion layer owns
# canonical model-feature mirroring so raw provenance remains auditable.
WINDOWS_SIGNALS_URL = os.getenv(
    "SEVENTH_SENSE_SIGNALS_URL", "http://10.73.51.247:8420/api/v1/signals/batch"
)
DEVICE_ID = os.getenv("SEVENTH_SENSE_DEVICE_ID", "unoq-01")
WINDOWS_COMMAND_POLL_URL = os.getenv(
    "SEVENTH_SENSE_COMMAND_POLL_URL",
    f"http://10.73.51.247:8420/api/v1/devices/arduino/commands/next?device_id={DEVICE_ID}",
)
COMMAND_SERVER_HOST = os.getenv("SEVENTH_SENSE_COMMAND_HOST", "0.0.0.0")
COMMAND_SERVER_PORT = int(os.getenv("SEVENTH_SENSE_COMMAND_PORT", "8765"))
COMMAND_TOKEN = os.getenv("SEVENTH_SENSE_COMMAND_TOKEN", "")

PIXEL_STATES = {
    "calm": 0,
    "load_rising": 1,
    "overload": 2,
    "focus": 3,
    "breathing": 4,
    "off": 5,
}

FORWARD_QUEUE_MAXSIZE = 200
FORWARD_BATCH_MAXSIZE = 25
FORWARD_FLUSH_INTERVAL_S = 1.0
FORWARD_REQUEST_TIMEOUT_S = 3.0
FORWARD_MAX_ATTEMPTS = 3
FORWARD_RETRY_BACKOFF_S = (0.5, 1.0)

forward_queue = queue.Queue(maxsize=FORWARD_QUEUE_MAXSIZE)
forward_dropped_lock = threading.Lock()
forward_dropped_count = 0
forwarder_started = False


def normalize_command(command, value):
    """Validate both LAN-pushed and backend-polled commands identically."""
    command = str(command or "")
    if command == "pixels_state":
        if isinstance(value, str):
            value = PIXEL_STATES.get(value.lower())
        if not isinstance(value, int) or value not in PIXEL_STATES.values():
            raise ValueError("invalid pixels_state value")
    elif command in {"buzzer_once", "outputs_clear"}:
        value = 0
    else:
        raise ValueError("unsupported command")
    return command, int(value)


class CommandHandler(BaseHTTPRequestHandler):
    """LAN-only command intake; hardware access stays on the App loop."""

    def log_message(self, format, *args):  # noqa: A002
        return

    def _respond(self, status, body):
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):  # noqa: N802
        if self.path != "/health":
            self._respond(404, {"status": "not_found"})
            return
        self._respond(
            200,
            {
                "status": "ready",
                "device_id": DEVICE_ID,
                "command_auth": "bearer" if COMMAND_TOKEN else "development_open",
            },
        )

    def do_POST(self):  # noqa: N802
        if self.path != "/command":
            self._respond(404, {"status": "not_found"})
            return
        if COMMAND_TOKEN and self.headers.get("Authorization") != f"Bearer {COMMAND_TOKEN}":
            self._respond(401, {"status": "rejected", "detail": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            command, value = normalize_command(body.get("command"), body.get("value"))
            command_queue.put_nowait((command, value))
        except (ValueError, TypeError, json.JSONDecodeError, queue.Full) as exc:
            self._respond(400, {"status": "rejected", "detail": str(exc)})
            return
        self._respond(202, {"status": "accepted", "command": command})


def command_server_worker():
    try:
        server = ThreadingHTTPServer((COMMAND_SERVER_HOST, COMMAND_SERVER_PORT), CommandHandler)
        print(f"COMMAND_SERVER_READY port={COMMAND_SERVER_PORT}", flush=True)
        server.serve_forever()
    except Exception as exc:
        print(f"COMMAND_SERVER_FAILED detail={exc}", flush=True)


def command_poller_worker():
    """Poll the laptop for commands when venue Wi-Fi blocks inbound ports."""
    last_error_log = 0.0
    while True:
        try:
            request = urllib.request.Request(
                WINDOWS_COMMAND_POLL_URL,
                headers={"Accept": "application/json"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=3.0) as response:
                body = json.loads(response.read().decode("utf-8"))
            item = body.get("command")
            if item:
                command, value = normalize_command(item.get("command"), item.get("value"))
                command_queue.put_nowait((command, value))
                print(
                    f"COMMAND_POLLED id={item.get('command_id')} command={command} value={value}",
                    flush=True,
                )
        except (urllib.error.HTTPError, urllib.error.URLError, json.JSONDecodeError,
                ValueError, TypeError, queue.Full) as exc:
            now = time.monotonic()
            if now - last_error_log >= 15.0:
                print(f"COMMAND_POLL_WAIT detail={exc}", flush=True)
                last_error_log = now
        time.sleep(0.75)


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
    """Map an internal (kind, value) tuple to a LiveSignalEvent body dict.
    Names/units preserved exactly from Step 2 - not aligned to the
    canonical feature-schema names yet; that is a later integration task."""
    common = {
        "event_id": str(uuid.uuid4()),
        "device_id": DEVICE_ID,
        "device_type": "arduino",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "quality": 1.0,
        "source_mode": "live",
    }
    if kind == "button":
        signal_type = BUTTON_NAMES.get(value, f"button.unknown[{value}]")
        common.update(signal_type=signal_type, value=1.0, unit=None,
                      metadata={"button_id": value})
    elif kind == "knob":
        common.update(signal_type="knob.intensity", value=float(value), unit=None, metadata={})
    elif kind == "distance":
        common.update(signal_type="distance.mm", value=float(value), unit="mm", metadata={})
    elif kind == "thermo_temp":
        common.update(signal_type="thermo.celsius", value=value / 100.0, unit="C", metadata={})
    elif kind == "thermo_humidity":
        common.update(signal_type="thermo.humidity", value=value / 100.0, unit="%RH", metadata={})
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
    global announced, inventory_logged, forwarder_started, command_server_started, command_poller_started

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

    if inventory_logged and not command_server_started:
        command_server_started = True
        threading.Thread(target=command_server_worker, daemon=True).start()

    if inventory_logged and not command_poller_started:
        command_poller_started = True
        threading.Thread(target=command_poller_worker, daemon=True).start()

    while True:
        try:
            command, value = command_queue.get_nowait()
        except queue.Empty:
            break
        try:
            Bridge.call(command, value)
            print(f"COMMAND_APPLIED command={command} value={value}", flush=True)
        except Exception as exc:
            print(f"COMMAND_FAILED command={command} detail={exc}", flush=True)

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
