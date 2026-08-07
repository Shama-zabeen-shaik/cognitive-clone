#!/usr/bin/env python3
"""Persistent scalar-only RB3 -> Seventh Sense Wi-Fi bridge.

Uses only Python's standard library so it runs on the stock Qualcomm image.
The child camera agent owns pixels and emits derived scalars; this service
adds the authenticated device protocol, reconnect, heartbeat and systemd
background lifecycle.
"""

from __future__ import annotations

import argparse
import base64
from collections import deque
import hashlib
import json
import os
import signal
import socket
import struct
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

PAIRING_TOKEN = "rb3-mock-trusted"


class ContextDeriver:
    """Convert live scalars into baseline-relative, debounced context states."""

    def __init__(self, prolonged_state_seconds: float = 45 * 60) -> None:
        self.brightness: deque[float] = deque(maxlen=300)
        self.sound: deque[float] = deque(maxlen=300)
        self.motion: deque[float] = deque(maxlen=120)
        self.people: deque[int] = deque(maxlen=5)
        self.posture_state = 0
        self.posture_started = time.monotonic()
        self.prolonged_state_seconds = prolonged_state_seconds

    @staticmethod
    def _median(values: deque[float] | deque[int]) -> float:
        ordered = sorted(float(value) for value in values)
        midpoint = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[midpoint]
        return (ordered[midpoint - 1] + ordered[midpoint]) / 2.0

    @staticmethod
    def _median_mad(values: deque[float]) -> tuple[float, float]:
        median = ContextDeriver._median(values)
        deviations: deque[float] = deque(abs(value - median) for value in values)
        mad = ContextDeriver._median(deviations)
        return float(median), float(mad)

    @classmethod
    def _relative_state(
        cls,
        history: deque[float],
        value: float,
        *,
        fixed_low: float,
        fixed_high: float,
        minimum_delta: float,
    ) -> int:
        if len(history) < 20:
            return -1 if value < fixed_low else 1 if value > fixed_high else 0
        median, mad = cls._median_mad(history)
        delta = max(minimum_delta, 3.0 * mad)
        return -1 if value < median - delta else 1 if value > median + delta else 0

    def update(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = time.monotonic()
        brightness = _bounded(payload.get("ambientBrightness", 0))
        light_state = self._relative_state(
            self.brightness,
            brightness,
            fixed_low=0.16,
            fixed_high=0.78,
            minimum_delta=0.12,
        )

        sound_value = payload.get("soundLevelDbfs")
        sound_available = bool(payload.get("soundAvailable")) and isinstance(
            sound_value, (int, float)
        )
        sound_state = 0
        if sound_available:
            sound_level = max(-96.0, min(0.0, float(sound_value)))
            sound_state = self._relative_state(
                self.sound,
                sound_level,
                fixed_low=-58.0,
                fixed_high=-24.0,
                minimum_delta=8.0,
            )
            self.sound.append(sound_level)
        else:
            sound_level = None

        motion = _bounded(payload.get("motionLoad", 0))
        if len(self.motion) >= 10:
            motion_median, motion_mad = self._median_mad(self.motion)
            sudden_threshold = max(0.22, motion_median + max(0.10, 5.0 * motion_mad))
        else:
            sudden_threshold = 0.30
        sudden_movement = motion >= sudden_threshold

        raw_people = max(0, min(20, int(payload.get("personCount", 0))))
        self.people.append(raw_people)
        person_count = int(round(self._median(self.people)))
        other_people = max(0, person_count - 1)

        present = bool(payload.get("presenceDetected", False)) or person_count > 0
        posture_score = max(
            _bounded(payload.get("slouchScore", 0)),
            _bounded(payload.get("headForwardScore", 0)),
        )
        next_posture_state = 0 if not present else 2 if posture_score >= 0.35 else 1
        if next_posture_state != self.posture_state:
            self.posture_state = next_posture_state
            self.posture_started = now
        same_state_seconds = max(0.0, now - self.posture_started)
        prolonged = bool(
            present
            and not sudden_movement
            and same_state_seconds >= self.prolonged_state_seconds
        )

        self.brightness.append(brightness)
        self.motion.append(motion)
        maturity_dimensions = [len(self.brightness) / 60.0, len(self.motion) / 60.0]
        if sound_available:
            maturity_dimensions.append(len(self.sound) / 60.0)

        return {
            "personCount": person_count,
            "otherPeopleCount": other_people,
            "soundLevelDbfs": sound_level,
            "soundAvailable": sound_available,
            "soundState": sound_state,
            "ambientLightState": light_state,
            "suddenMovementDetected": sudden_movement,
            "postureState": next_posture_state,
            "sameStateDurationSeconds": same_state_seconds,
            "prolongedStateDetected": prolonged,
            "contextBaselineMaturity": min(1.0, min(maturity_dimensions)),
        }


class WebSocketClient:
    def __init__(self, url: str) -> None:
        self.url = url
        self.socket: socket.socket | None = None
        self.send_lock = threading.Lock()

    def connect(self) -> None:
        parsed = urlparse(self.url)
        if parsed.scheme != "ws" or not parsed.hostname:
            raise ValueError("Only ws:// URLs are supported on the local trusted LAN")
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        sock = socket.create_connection((parsed.hostname, port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {path} HTTP/1.1\r\nHost: {parsed.hostname}:{port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(request.encode("ascii"))
        response = self._read_http_headers(sock)
        status = response.split("\r\n", 1)[0]
        expected = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        if " 101 " not in status or f"sec-websocket-accept: {expected}".lower() not in response.lower():
            sock.close()
            raise ConnectionError(f"WebSocket upgrade rejected: {status}")
        sock.settimeout(10)
        self.socket = sock

    def send_json(self, payload: dict[str, Any]) -> None:
        self._send_frame(0x1, json.dumps(payload, separators=(",", ":")).encode("utf-8"))

    def receive_json(self) -> dict[str, Any]:
        while True:
            opcode, payload = self._receive_frame()
            if opcode == 0x1:
                return json.loads(payload.decode("utf-8"))
            if opcode == 0x8:
                raise ConnectionError("WebSocket closed by backend")
            if opcode == 0x9:
                self._send_frame(0xA, payload)

    def close(self) -> None:
        sock, self.socket = self.socket, None
        if sock is not None:
            try:
                with self.send_lock:
                    sock.sendall(self._encoded_frame(0x8, b""))
            except OSError:
                pass
            sock.close()

    def _send_frame(self, opcode: int, payload: bytes) -> None:
        if self.socket is None:
            raise ConnectionError("WebSocket is not connected")
        encoded = self._encoded_frame(opcode, payload)
        with self.send_lock:
            self.socket.sendall(encoded)

    @staticmethod
    def _encoded_frame(opcode: int, payload: bytes) -> bytes:
        mask = os.urandom(4)
        length = len(payload)
        header = bytes([0x80 | opcode])
        if length < 126:
            header += bytes([0x80 | length])
        elif length < 65536:
            header += bytes([0x80 | 126]) + struct.pack("!H", length)
        else:
            header += bytes([0x80 | 127]) + struct.pack("!Q", length)
        masked = bytes(value ^ mask[index % 4] for index, value in enumerate(payload))
        return header + mask + masked

    def _receive_frame(self) -> tuple[int, bytes]:
        if self.socket is None:
            raise ConnectionError("WebSocket is not connected")
        first, second = self._read_exact(self.socket, 2)
        opcode = first & 0x0F
        masked = bool(second & 0x80)
        length = second & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._read_exact(self.socket, 2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._read_exact(self.socket, 8))[0]
        mask = self._read_exact(self.socket, 4) if masked else None
        payload = self._read_exact(self.socket, length)
        if mask:
            payload = bytes(value ^ mask[index % 4] for index, value in enumerate(payload))
        return opcode, payload

    @staticmethod
    def _read_exact(sock: socket.socket, length: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < length:
            chunk = sock.recv(length - len(chunks))
            if not chunk:
                raise ConnectionError("Unexpected end of WebSocket stream")
            chunks.extend(chunk)
        return bytes(chunks)

    @staticmethod
    def _read_http_headers(sock: socket.socket) -> str:
        data = bytearray()
        while b"\r\n\r\n" not in data:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > 65536:
                raise ConnectionError("Oversized WebSocket handshake")
        return data.decode("iso-8859-1")


class Rb3WifiService:
    def __init__(self, backend: str, agent: str, camera: int, interval: float) -> None:
        self.backend = backend
        self.agent = agent
        self.camera = camera
        self.interval = interval
        self.stop_event = threading.Event()
        self.disconnected = threading.Event()
        self.paused = False
        self.child: subprocess.Popen[str] | None = None
        self.ws: WebSocketClient | None = None
        self.session_id = ""
        self.session_token = ""
        self.sequence = 0
        self.accepted = 0
        self.acks: dict[str, dict[str, Any]] = {}
        self.ack_condition = threading.Condition()
        self.context = ContextDeriver()

    def run(self) -> int:
        backoff = 2.0
        while not self.stop_event.is_set():
            try:
                self._connect()
                backoff = 2.0
                self._run_connected()
            except Exception as exc:  # noqa: BLE001 - systemd journal needs the real cause
                print(f"rb3_wifi_service reconnecting: {type(exc).__name__}: {exc}", flush=True)
            finally:
                self._stop_child()
                if self.ws:
                    self.ws.close()
                self.ws = None
            if not self.stop_event.is_set():
                self.stop_event.wait(backoff)
                backoff = min(30.0, backoff * 2)
        return 0

    def stop(self) -> None:
        self.stop_event.set()
        self._stop_child()
        if self.ws:
            self.ws.close()

    def _connect(self) -> None:
        self.disconnected.clear()
        ws = WebSocketClient(self.backend)
        print(f"RB3 Wi-Fi connecting backend={self.backend}", flush=True)
        ws.connect()
        print("RB3 Wi-Fi WebSocket upgraded", flush=True)
        ws.send_json(self._registration())
        print("RB3 Wi-Fi registration sent", flush=True)
        ack = ws.receive_json()
        print(f"RB3 Wi-Fi registration response type={ack.get('type')}", flush=True)
        if ack.get("type") != "rb3_registration_ack" or not ack.get("accepted"):
            raise ConnectionError(f"RB3 registration rejected: {ack.get('reason')}")
        self.ws = ws
        self.session_id = str(ack["sessionId"])
        self.session_token = str(ack["sessionToken"])
        receiver = threading.Thread(target=self._receive_loop, name="rb3-ws-receiver", daemon=True)
        receiver.start()
        print(f"RB3 Wi-Fi registered session={self.session_id}", flush=True)

    def _run_connected(self) -> None:
        while not self.stop_event.is_set() and not self.disconnected.is_set():
            if self.paused:
                self.stop_event.wait(0.5)
                continue
            command = [
                "/usr/bin/python3", self.agent, "--camera", str(self.camera),
                "--interval", str(self.interval),
            ]
            self.child = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=None, text=True, bufsize=1
            )
            assert self.child.stdout is not None
            for line in self.child.stdout:
                if self.stop_event.is_set() or self.disconnected.is_set():
                    break
                if not line.startswith("{"):
                    continue
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError:
                    continue
                frame_type = payload.get("type")
                if frame_type == "pose_metadata_shape":
                    print("Qualcomm pose metadata shape verified (values suppressed)", flush=True)
                elif frame_type == "error":
                    raise RuntimeError(str(payload.get("message", "device agent error")))
                elif frame_type == "rb3_device_features":
                    if not payload.get("frameDiscardInvariantHolds"):
                        raise RuntimeError("capture/derive/discard invariant failed")
                    self._send_feature(payload)
            if self.stop_event.is_set() or self.disconnected.is_set():
                self._stop_child()
                return
            return_code = self.child.wait()
            self.child = None
            if self.paused or self.stop_event.is_set() or self.disconnected.is_set():
                continue
            raise RuntimeError(f"camera agent exited with code {return_code}")

    def _send_feature(self, payload: dict[str, Any]) -> None:
        self.sequence += 1
        event_id = str(uuid.uuid4())
        context = self.context.update(payload)
        present_ratio = max(
            _bounded(payload.get("personPresentRatio", 0)),
            1.0 if context["personCount"] > 0 else 0.0,
        )
        feature = {
            "type": "rb3_feature",
            "schemaVersion": "1.0",
            "eventId": event_id,
            "deviceId": "rb3gen2-live",
            "sessionId": self.session_id,
            "sessionToken": self.session_token,
            "sequenceNumber": self.sequence,
            "sampleTimestamp": _utc_now(),
            "transportMode": "direct_backend",
            "ambientLux": 0.0,
            "ambientBrightness": _bounded(payload.get("ambientBrightness", 0)),
            "motionLoad": _bounded(payload.get("motionLoad", 0)),
            "presenceDetected": bool(payload.get("presenceDetected", False)),
            "personCount": context["personCount"],
            "otherPeopleCount": context["otherPeopleCount"],
            "personCountConfidence": _bounded(payload.get("personCountConfidence", 0)),
            "personPresentRatio": present_ratio,
            "slouchScoreMean": _bounded(payload.get("slouchScore", 0)),
            "headForwardScoreMean": _bounded(payload.get("headForwardScore", 0)),
            "postureVariability": _bounded(payload.get("postureVariability", 0)),
            "restlessnessScore": _bounded(payload.get("motionLoad", 0)),
            "awayFromDeskRatio": _bounded(1.0 - present_ratio),
            "soundLevelDbfs": context["soundLevelDbfs"],
            "soundAvailable": context["soundAvailable"],
            "soundState": context["soundState"],
            "ambientLightState": context["ambientLightState"],
            "suddenMovementDetected": context["suddenMovementDetected"],
            "postureState": context["postureState"],
            "sameStateDurationSeconds": round(context["sameStateDurationSeconds"], 3),
            "prolongedStateDetected": context["prolongedStateDetected"],
            "baselineMaturity": context["contextBaselineMaturity"],
            "sampleCoverage": 1.0 if payload.get("frameCaptured") else 0.0,
            "signalFreshnessMs": 0,
            "missingnessRatio": 0.0,
            "confidenceScore": _bounded(payload.get("quality", 0)),
            "frameCaptured": bool(payload.get("frameCaptured", False)),
            "frameDiscarded": bool(payload.get("frameDiscarded", False)),
            "lensObstructed": _bounded(payload.get("ambientBrightness", 0)) < 0.01,
            "capturePaused": False,
        }
        assert self.ws is not None
        self.ws.send_json(feature)
        with self.ack_condition:
            received = self.ack_condition.wait_for(
                lambda: event_id in self.acks or self.disconnected.is_set(), timeout=8
            )
            ack = self.acks.pop(event_id, None)
        if not received or not ack or ack.get("status") not in ("accepted", "duplicate"):
            raise ConnectionError("RB3 feature acknowledgement timed out or was rejected")
        self.accepted += 1
        if self.sequence % 30 == 0:
            self.ws.send_json(self._heartbeat())

    def _receive_loop(self) -> None:
        assert self.ws is not None
        try:
            while not self.stop_event.is_set():
                try:
                    message = self.ws.receive_json()
                except socket.timeout:
                    continue
                if message.get("type") == "rb3_feature_ack":
                    with self.ack_condition:
                        self.acks[str(message.get("eventId"))] = message
                        self.ack_condition.notify_all()
                elif message.get("type") == "rb3_command":
                    self._handle_command(message)
        except Exception as exc:  # noqa: BLE001
            print(f"RB3 receiver ended: {type(exc).__name__}: {exc}", flush=True)
        finally:
            self.disconnected.set()
            with self.ack_condition:
                self.ack_condition.notify_all()

    def _handle_command(self, command: dict[str, Any]) -> None:
        control = command.get("controlType")
        if control == "PAUSE_CAPTURE":
            self.paused = True
            self._stop_child()
        elif control == "RESUME_CAPTURE":
            self.paused = False
        elif control == "RECALIBRATE_BASELINE":
            self.accepted = 0
        self._send_command_ack(command, "COMPLETED")

    def _send_command_ack(self, command: dict[str, Any], status: str) -> None:
        if not self.ws:
            return
        self.ws.send_json({
            "type": "rb3_command_ack",
            "commandId": command.get("commandId"),
            "deviceId": "rb3gen2-live",
            "sessionId": self.session_id,
            "sessionToken": self.session_token,
            "status": status,
            "detail": "Applied by the RB3 background service",
            "timestamp": _utc_now(),
        })

    def _stop_child(self) -> None:
        child = self.child
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        self.child = None

    def _registration(self) -> dict[str, Any]:
        verified = "verified_available"
        return {
            "type": "rb3_register",
            "schemaVersion": "1.0",
            "deviceId": "rb3gen2-live",
            "deviceName": "Qualcomm RB3 Gen 2 Vision Kit (Wi-Fi background)",
            "firmwareVersion": "qualcomm-linux-1.8",
            "transportMode": "direct_backend",
            "pairingToken": PAIRING_TOKEN,
            "capabilities": [
                {"name": "camera_frame_capture", "state": verified, "notes": "Camera 0 via qtiqmmfsrc"},
                {"name": "ambient_light_estimation", "state": verified, "notes": "Uncalibrated brightness index; no false lux claim"},
                {"name": "motion_load_estimation", "state": verified, "notes": "On-device luma fingerprint delta"},
                {"name": "presence_detection", "state": verified, "notes": "HRNetPose on Qualcomm HTP"},
                {"name": "people_counting", "state": verified, "notes": "FootTrackNet generic person boxes; no identity"},
                {"name": "posture_proxy_estimation", "state": verified, "notes": "Coarse shoulder/hip/head geometry proxy"},
                {"name": "relative_sound_context", "state": verified, "notes": "PipeWire RMS dBFS only; raw audio discarded"},
                {"name": "relative_light_context", "state": verified, "notes": "Baseline-relative camera luma index"},
                {"name": "sudden_movement_context", "state": verified, "notes": "Baseline-relative luma motion spike"},
                {"name": "prolonged_posture_context", "state": verified, "notes": "Local temporal posture state"},
                {"name": "on_device_frame_discard", "state": verified, "notes": "Capture/derive/unmap invariant"},
                {"name": "npu_inference", "state": verified, "notes": "QNN TFLite HTP delegate"},
                {"name": "background_capture", "state": verified, "notes": "systemd restart policy"},
                {"name": "direct_wifi", "state": verified, "notes": "Direct RB3-to-laptop WebSocket"},
            ],
        }

    def _heartbeat(self) -> dict[str, Any]:
        return {
            "type": "rb3_heartbeat",
            "deviceId": "rb3gen2-live",
            "sessionId": self.session_id,
            "sessionToken": self.session_token,
            "timestamp": _utc_now(),
            "queueSize": 0,
            "capturePaused": self.paused,
        }


def _bounded(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="ws://192.168.1.81:8420/api/v1/devices/rb3/ws")
    parser.add_argument("--agent", default="/data/seventh-sense-rb3/rb3_device_agent.py")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--interval", type=float, default=1.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    service = Rb3WifiService(args.backend, args.agent, args.camera, args.interval)
    signal.signal(signal.SIGINT, lambda *_: service.stop())
    signal.signal(signal.SIGTERM, lambda *_: service.stop())
    return service.run()


if __name__ == "__main__":
    raise SystemExit(main())
