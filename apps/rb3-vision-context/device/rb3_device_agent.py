#!/usr/bin/env python3
"""Privacy-safe live feature agent for the RB3 Gen 2 Vision Kit.

Runs on Qualcomm Linux. Camera buffers stay on-device and are mapped only
long enough to derive a small luma fingerprint. Pose inference metadata is
reduced to counts/confidence before output. Only newline-delimited JSON scalar
features are written to stdout; raw pixels and keypoint coordinates are never
written, persisted, or transmitted.
"""

from __future__ import annotations

import argparse
import array
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GLib", "2.0")
from gi.repository import GLib, Gst  # noqa: E402

from posture_geometry import extract_keypoints, posture_scores  # noqa: E402


def emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, separators=(",", ":")), flush=True)


def _make(factory: str, name: str) -> Gst.Element:
    element = Gst.ElementFactory.make(factory, name)
    if element is None:
        raise RuntimeError(f"GStreamer element is unavailable: {factory}")
    return element


def _link(*elements: Gst.Element) -> None:
    for source, target in zip(elements, elements[1:]):
        if not source.link(target):
            raise RuntimeError(
                f"Unable to link {source.get_name()} to {target.get_name()}"
            )


def _bounded(value: float) -> float:
    return max(0.0, min(1.0, value))


def _posture_variability(samples: list[float]) -> float:
    if len(samples) < 2:
        return 0.0
    mean = math.fsum(samples) / len(samples)
    return math.sqrt(math.fsum((sample - mean) ** 2 for sample in samples) / len(samples))


class AudioLevelMonitor:
    """Reduce the local microphone stream to one dBFS scalar per second.

    PipeWire owns the board-specific microphone route. Raw samples exist only
    inside the pipe between ``parec`` and this process and are immediately
    discarded after the RMS calculation.
    """

    def __init__(self, source: str) -> None:
        self.source = source
        self.level_dbfs: float | None = None
        self.sample_at = 0.0
        self.error: str | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._process: subprocess.Popen[bytes] | None = None

    def start(self) -> None:
        if not self.source:
            return
        self._thread = threading.Thread(target=self._run, name="rb3-audio-level", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        process = self._process
        if process is not None and process.poll() is None:
            process.terminate()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def snapshot(self) -> tuple[float | None, float, str | None]:
        with self._lock:
            return self.level_dbfs, self.sample_at, self.error

    def _run(self) -> None:
        command = [
            "parec",
            f"--device={self.source}",
            "--raw",
            "--rate=16000",
            "--channels=1",
            "--format=s16le",
        ]
        while not self._stop.is_set():
            try:
                self._process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    bufsize=0,
                )
                assert self._process.stdout is not None
                while not self._stop.is_set():
                    raw = self._process.stdout.read(32000)
                    if len(raw) < 3200:
                        raise RuntimeError("microphone stream ended")
                    samples = array.array("h")
                    samples.frombytes(raw[: len(raw) - (len(raw) % 2)])
                    if sys.byteorder != "little":
                        samples.byteswap()
                    rms = math.sqrt(
                        math.fsum(float(sample) * float(sample) for sample in samples)
                        / max(1, len(samples))
                    ) / 32768.0
                    level = max(-96.0, min(0.0, 20.0 * math.log10(max(rms, 1e-9))))
                    with self._lock:
                        self.level_dbfs = level
                        self.sample_at = time.monotonic()
                        self.error = None
            except (OSError, RuntimeError) as exc:
                with self._lock:
                    self.error = f"{type(exc).__name__}:{exc}"
            finally:
                process, self._process = self._process, None
                if process is not None and process.poll() is None:
                    process.terminate()
                if process is not None:
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                if not self._stop.is_set():
                    self._stop.wait(2)


def _metadata_summary(value: Any) -> tuple[int, float]:
    """Return keypoint-like item count and mean confidence without coordinates."""
    confidences: list[float] = []
    keypoint_like = 0

    def walk(item: Any) -> None:
        nonlocal keypoint_like
        if isinstance(item, dict):
            keys = {str(key).lower() for key in item}
            has_xy = (
                ("x" in keys and "y" in keys)
                or "point" in keys
                or "coordinate" in keys
            )
            if has_xy:
                keypoint_like += 1
            for key, nested in item.items():
                normalized = str(key).lower()
                if normalized in {"confidence", "score", "probability"}:
                    try:
                        candidate = float(nested)
                        if candidate > 1.0:
                            candidate /= 100.0
                        if math.isfinite(candidate):
                            confidences.append(_bounded(candidate))
                    except (TypeError, ValueError):
                        pass
                else:
                    walk(nested)
        elif isinstance(item, list):
            for nested in item:
                walk(nested)

    walk(value)
    confidence = sum(confidences) / len(confidences) if confidences else 0.0
    return keypoint_like, confidence


def _metadata_shape(value: Any, depth: int = 0) -> Any:
    """Describe container/key structure without exposing any pose values."""
    if depth >= 6:
        return type(value).__name__
    if isinstance(value, dict):
        return {
            "type": "object",
            "fields": {
                str(key): _metadata_shape(nested, depth + 1)
                for key, nested in value.items()
            },
        }
    if isinstance(value, list):
        return {
            "type": "list",
            "length": len(value),
            "item": _metadata_shape(value[0], depth + 1) if value else None,
        }
    return type(value).__name__


def _gst_value_to_python(value: Any) -> Any:
    """Convert Gst.Structure/GValue containers without logging their values."""
    if isinstance(value, Gst.Structure):
        return {
            value.nth_field_name(index): _gst_value_to_python(
                value.get_value(value.nth_field_name(index))
            )
            for index in range(value.n_fields())
        }
    if isinstance(value, (list, tuple)):
        return [_gst_value_to_python(item) for item in value]
    try:
        if not isinstance(value, (str, bytes, bytearray, dict)):
            return [_gst_value_to_python(item) for item in value]
    except TypeError:
        pass
    return value


def _parse_pose_metadata(text: str) -> Any:
    """Parse JSON or GStreamer structure text entirely on-device."""
    candidates = [text, text.rstrip("\x00")]
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace >= 0 and last_brace > first_brace:
        candidates.append(text[first_brace : last_brace + 1])
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    structure, _end = Gst.Structure.from_string(text)
    if structure is None:
        raise ValueError("unsupported pose metadata framing")
    return _gst_value_to_python(structure)


@dataclass
class LiveState:
    ambient_brightness: float = 0.0
    motion_load: float = 0.0
    pose_detected: bool = False
    pose_keypoint_count: int = 0
    pose_confidence: float = 0.0
    person_count: int = 0
    person_count_confidence: float = 0.0
    slouch_score: float = 0.0
    head_forward_score: float = 0.0
    posture_samples: list[float] = field(default_factory=list, repr=False)
    env_sample_at: float = 0.0
    pose_sample_at: float = 0.0
    people_sample_at: float = 0.0
    frames_captured: int = 0
    frames_discarded: int = 0
    previous_fingerprint: list[int] | None = field(default=None, repr=False)


class Rb3DeviceAgent:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.state = LiveState()
        self.pipeline = Gst.Pipeline.new("seventh-sense-rb3-live")
        self.loop = GLib.MainLoop()
        self.events_emitted = 0
        self.started_at = time.monotonic()
        self.last_error: str | None = None
        self.pose_shape_emitted = False
        self.people_shape_emitted = False
        self.audio = AudioLevelMonitor(args.audio_source)

    def build(self) -> None:
        source = _make("qtiqmmfsrc", "camera")
        source.set_property("camera", self.args.camera)
        source_caps = _make("capsfilter", "camera-caps")
        source_caps.set_property(
            "caps",
            Gst.Caps.from_string(
                "video/x-raw,format=NV12,width=1280,height=720,framerate=30/1"
            ),
        )
        tee = _make("tee", "camera-tee")

        env_queue = _make("queue", "env-queue")
        env_queue.set_property("leaky", 2)
        env_queue.set_property("max-size-buffers", 1)
        env_rate = _make("videorate", "env-rate")
        env_rate.set_property("drop-only", True)
        env_convert = _make("videoconvert", "env-convert")
        env_scale = _make("videoscale", "env-scale")
        env_caps = _make("capsfilter", "env-caps")
        env_caps.set_property(
            "caps",
            Gst.Caps.from_string(
                "video/x-raw,format=GRAY8,width=160,height=90,framerate=2/1"
            ),
        )
        env_sink = _make("appsink", "env-sink")
        env_sink.set_property("emit-signals", True)
        env_sink.set_property("max-buffers", 1)
        env_sink.set_property("drop", True)
        env_sink.set_property("sync", False)
        env_sink.connect("new-sample", self._on_env_sample)

        elements = [
            source,
            source_caps,
            tee,
            env_queue,
            env_rate,
            env_convert,
            env_scale,
            env_caps,
            env_sink,
        ]

        pose_elements: list[Gst.Element] = []
        if not self.args.no_pose:
            pose_queue = _make("queue", "pose-queue")
            pose_queue.set_property("leaky", 2)
            pose_queue.set_property("max-size-buffers", 1)
            pose_rate = _make("videorate", "pose-rate")
            pose_rate.set_property("drop-only", True)
            pose_rate_caps = _make("capsfilter", "pose-rate-caps")
            pose_rate_caps.set_property(
                "caps", Gst.Caps.from_string("video/x-raw,framerate=5/1")
            )
            converter = _make("qtimlvconverter", "pose-converter")
            converter.set_property("engine", "fcv")
            inference = _make("qtimltflite", "pose-inference")
            inference.set_property("model", self.args.pose_model)
            inference.set_property("delegate", "external")
            inference.set_property(
                "external-delegate-path", "libQnnTFLiteDelegate.so"
            )
            delegate_options = Gst.Structure.new_empty("QNNExternalDelegate")
            delegate_options.set_value("backend_type", "htp")
            inference.set_property("external-delegate-options", delegate_options)
            postprocess = _make("qtimlpostprocess", "pose-postprocess")
            postprocess.set_property("module", "hrnet")
            postprocess.set_property("results", 1)
            postprocess.set_property("labels", self.args.pose_labels)
            postprocess.set_property("settings", self.args.pose_settings)
            text_caps = _make("capsfilter", "pose-text-caps")
            text_caps.set_property("caps", Gst.Caps.from_string("text/x-raw"))
            parser = _make("qtimlmetaparser", "pose-json-parser")
            parser.set_property("module", "json")
            pose_sink = _make("appsink", "pose-sink")
            pose_sink.set_property("emit-signals", True)
            pose_sink.set_property("max-buffers", 1)
            pose_sink.set_property("drop", True)
            pose_sink.set_property("sync", False)
            pose_sink.connect("new-sample", self._on_pose_sample)
            pose_elements = [
                pose_queue,
                pose_rate,
                pose_rate_caps,
                converter,
                inference,
                postprocess,
                text_caps,
                parser,
                pose_sink,
            ]
            elements.extend(pose_elements)

        people_elements: list[Gst.Element] = []
        if not self.args.no_people and os.path.exists(self.args.people_model):
            people_queue = _make("queue", "people-queue")
            people_queue.set_property("leaky", 2)
            people_queue.set_property("max-size-buffers", 1)
            people_rate = _make("videorate", "people-rate")
            people_rate.set_property("drop-only", True)
            people_rate_caps = _make("capsfilter", "people-rate-caps")
            people_rate_caps.set_property(
                "caps", Gst.Caps.from_string("video/x-raw,framerate=2/1")
            )
            people_converter = _make("qtimlvconverter", "people-converter")
            people_inference = _make("qtimltflite", "people-inference")
            people_inference.set_property("model", self.args.people_model)
            people_inference.set_property("delegate", "external")
            people_inference.set_property(
                "external-delegate-path", "libQnnTFLiteDelegate.so"
            )
            people_delegate_options = Gst.Structure.new_empty("QNNExternalDelegate")
            people_delegate_options.set_value("backend_type", "htp")
            people_inference.set_property(
                "external-delegate-options", people_delegate_options
            )
            people_postprocess = _make("qtimlpostprocess", "people-postprocess")
            people_postprocess.set_property("module", "qpd")
            people_postprocess.set_property("results", 10)
            people_postprocess.set_property("labels", self.args.people_labels)
            people_text_caps = _make("capsfilter", "people-text-caps")
            people_text_caps.set_property("caps", Gst.Caps.from_string("text/x-raw"))
            # qpd stores detections as Gst metadata. The parser materializes
            # that metadata as UTF-8 JSON for the privacy-safe scalar counter
            # below; without it the appsink buffer contains no labels.
            people_parser = _make("qtimlmetaparser", "people-json-parser")
            people_parser.set_property("module", "json")
            people_sink = _make("appsink", "people-sink")
            people_sink.set_property("emit-signals", True)
            people_sink.set_property("max-buffers", 1)
            people_sink.set_property("drop", True)
            people_sink.set_property("sync", False)
            people_sink.connect("new-sample", self._on_people_sample)
            people_elements = [
                people_queue,
                people_rate,
                people_rate_caps,
                people_converter,
                people_inference,
                people_postprocess,
                people_text_caps,
                people_parser,
                people_sink,
            ]
            elements.extend(people_elements)

        for element in elements:
            self.pipeline.add(element)

        _link(source, source_caps, tee)
        _link(
            tee,
            env_queue,
            env_rate,
            env_convert,
            env_scale,
            env_caps,
            env_sink,
        )
        if pose_elements:
            _link(tee, *pose_elements)
        if people_elements:
            _link(tee, *people_elements)

        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_bus_message)

    def _on_env_sample(self, sink: Gst.Element) -> Gst.FlowReturn:
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.ERROR
        buffer = sample.get_buffer()
        mapped, info = buffer.map(Gst.MapFlags.READ)
        if not mapped:
            return Gst.FlowReturn.ERROR
        self.state.frames_captured += 1
        try:
            data = info.data
            # A 16x9 luma fingerprint is derived in-memory. It is too coarse
            # to reconstruct an image and is retained only for the next motion
            # comparison. The mapped camera buffer is always unmapped below.
            row_stride = max(160, len(data) // 90)
            fingerprint = [
                sum(
                    int(data[(row * 10 + y) * row_stride + (column * 10 + x)])
                    for y in range(10)
                    for x in range(10)
                )
                // 100
                for row in range(9)
                for column in range(16)
            ]
            self.state.ambient_brightness = sum(fingerprint) / (
                len(fingerprint) * 255.0
            )
            previous = self.state.previous_fingerprint
            if previous is not None:
                delta = sum(
                    abs(current - old)
                    for current, old in zip(fingerprint, previous)
                ) / (len(fingerprint) * 255.0)
                self.state.motion_load = _bounded(delta * 4.0)
            self.state.previous_fingerprint = fingerprint
            self.state.env_sample_at = time.monotonic()
        finally:
            buffer.unmap(info)
            self.state.frames_discarded += 1
        return Gst.FlowReturn.OK

    def _on_pose_sample(self, sink: Gst.Element) -> Gst.FlowReturn:
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.ERROR
        buffer = sample.get_buffer()
        mapped, info = buffer.map(Gst.MapFlags.READ)
        if not mapped:
            return Gst.FlowReturn.ERROR
        try:
            text = bytes(info.data).decode("utf-8", errors="replace").strip()
            parsed = _parse_pose_metadata(text)
            if not self.pose_shape_emitted:
                emit({"type": "pose_metadata_shape", "shape": _metadata_shape(parsed)})
                self.pose_shape_emitted = True
            keypoints, confidence = _metadata_summary(parsed)
            points = extract_keypoints(parsed)
            slouch, head_forward, geometry_confidence = posture_scores(points)
            self.state.pose_keypoint_count = keypoints
            self.state.pose_confidence = min(confidence, geometry_confidence) if geometry_confidence else confidence
            self.state.slouch_score = slouch
            self.state.head_forward_score = head_forward
            if geometry_confidence >= 0.1:
                self.state.posture_samples.append(slouch)
                self.state.posture_samples = self.state.posture_samples[-30:]
            self.state.pose_detected = keypoints >= 5 and confidence >= 0.1
            self.state.pose_sample_at = time.monotonic()
        except (json.JSONDecodeError, UnicodeError, ValueError) as exc:
            self.last_error = (
                f"pose_metadata_parse:{type(exc).__name__}:"
                f"length={len(text)}:first={ord(text[0]) if text else -1}:"
                f"last={ord(text[-1]) if text else -1}"
            )
        finally:
            buffer.unmap(info)
        return Gst.FlowReturn.OK

    def _on_people_sample(self, sink: Gst.Element) -> Gst.FlowReturn:
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.ERROR
        buffer = sample.get_buffer()
        mapped, info = buffer.map(Gst.MapFlags.READ)
        if not mapped:
            return Gst.FlowReturn.ERROR
        try:
            text = bytes(info.data).decode("utf-8", errors="replace").strip("\x00")
            # Qualcomm's qpd metadata contains one literal ``person`` label per
            # accepted person box. No coordinates or boxes leave this process.
            person_matches = re.findall(r"(?i)(?<![a-z])person(?![a-z])", text)
            confidence_matches = re.findall(
                r"(?i)person.*?confidence[^0-9]*([0-9]+(?:\.[0-9]+)?)", text
            )
            confidences = [
                _bounded(float(value) / (100.0 if float(value) > 1.0 else 1.0))
                for value in confidence_matches
            ]
            self.state.person_count = min(20, len(person_matches))
            self.state.person_count_confidence = (
                sum(confidences) / len(confidences)
                if confidences
                else (0.7 if person_matches else 1.0)
            )
            self.state.people_sample_at = time.monotonic()
            if not self.people_shape_emitted:
                emit({"type": "people_metadata_verified", "scalarOnly": True})
                self.people_shape_emitted = True
        finally:
            buffer.unmap(info)
        return Gst.FlowReturn.OK

    def _on_bus_message(
        self, _bus: Gst.Bus, message: Gst.Message
    ) -> None:
        if message.type == Gst.MessageType.ERROR:
            error, debug = message.parse_error()
            self.last_error = error.message
            emit(
                {
                    "type": "error",
                    "message": error.message,
                    "debug": debug or "",
                }
            )
            self.loop.quit()
        elif message.type == Gst.MessageType.EOS:
            self.loop.quit()

    def _emit_features(self) -> bool:
        now = time.monotonic()
        env_fresh = now - self.state.env_sample_at <= 2.5
        pose_fresh = now - self.state.pose_sample_at <= 3.0
        people_fresh = now - self.state.people_sample_at <= 3.0
        sound_level, audio_sample_at, audio_error = self.audio.snapshot()
        audio_fresh = sound_level is not None and now - audio_sample_at <= 4.0
        invariant = self.state.frames_captured == self.state.frames_discarded

        # Do not publish startup placeholders. Four environmental samples are
        # enough for camera exposure to settle and for a motion delta to exist.
        if not env_fresh or self.state.frames_captured < 4:
            if now - self.started_at > 20.0:
                emit({"type": "error", "message": "camera_warmup_timeout"})
                self.loop.quit()
                return False
            return True

        emit(
            {
                "type": "rb3_device_features",
                "source": "live",
                "ambientBrightness": round(self.state.ambient_brightness, 6),
                "motionLoad": round(self.state.motion_load, 6),
                "presenceDetected": bool(
                    (people_fresh and self.state.person_count > 0)
                    or (pose_fresh and self.state.pose_detected)
                ),
                "personCount": self.state.person_count if people_fresh else 0,
                "personCountConfidence": round(
                    self.state.person_count_confidence if people_fresh else 0.0, 6
                ),
                "personPresentRatio": round(
                    self.state.pose_confidence if pose_fresh else 0.0, 6
                ),
                "poseKeypointCount": (
                    self.state.pose_keypoint_count if pose_fresh else 0
                ),
                "poseConfidence": round(
                    self.state.pose_confidence if pose_fresh else 0.0, 6
                ),
                "slouchScore": round(self.state.slouch_score if pose_fresh else 0.0, 6),
                "headForwardScore": round(self.state.head_forward_score if pose_fresh else 0.0, 6),
                "postureVariability": round(
                    _posture_variability(self.state.posture_samples) if pose_fresh else 0.0,
                    6,
                ),
                "soundLevelDbfs": round(sound_level, 3) if audio_fresh else None,
                "soundAvailable": bool(audio_fresh),
                "frameCaptured": env_fresh,
                "frameDiscarded": bool(env_fresh and invariant),
                "frameDiscardInvariantHolds": invariant,
                "framesCaptured": self.state.frames_captured,
                "framesDiscarded": self.state.frames_discarded,
                "quality": round(
                    _bounded(
                        (0.5 if env_fresh else 0.0)
                        + (0.5 * self.state.pose_confidence if pose_fresh else 0.0)
                    ),
                    6,
                ),
                "error": self.last_error,
                "audioError": audio_error,
            }
        )
        self.events_emitted += 1
        if self.args.max_events and self.events_emitted >= self.args.max_events:
            self.pipeline.send_event(Gst.Event.new_eos())
            return False
        return True

    def run(self) -> int:
        self.build()
        self.audio.start()
        emit(
            {
                "type": "ready",
                "device": "rb3gen2-vision-kit",
                "camera": self.args.camera,
                "poseEnabled": not self.args.no_pose,
                "peopleCountingEnabled": not self.args.no_people,
                "audioLevelEnabled": bool(self.args.audio_source),
                "privacy": "capture-derive-discard; scalar-output-only",
            }
        )
        GLib.timeout_add(int(self.args.interval * 1000), self._emit_features)
        result = self.pipeline.set_state(Gst.State.PLAYING)
        if result == Gst.StateChangeReturn.FAILURE:
            emit({"type": "error", "message": "pipeline_failed_to_start"})
            return 2
        try:
            self.loop.run()
        finally:
            self.pipeline.set_state(Gst.State.NULL)
            self.audio.stop()
        return 1 if self.last_error else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=0, choices=(0, 1))
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--max-events", type=int, default=0)
    parser.add_argument("--no-pose", action="store_true")
    parser.add_argument("--no-people", action="store_true")
    parser.add_argument(
        "--people-model", default="/opt/models/foot_track_net.tflite"
    )
    parser.add_argument(
        "--people-labels", default="/opt/models/foot_track_net_labels.txt"
    )
    parser.add_argument(
        "--audio-source", default="pal_source_speaker_mic"
    )
    parser.add_argument(
        "--pose-model",
        default="/data/seventh-sense-rb3/models/hrnet_pose_quantized.tflite",
    )
    parser.add_argument(
        "--pose-labels",
        default="/data/seventh-sense-rb3/labels/hrnet_pose.json",
    )
    parser.add_argument(
        "--pose-settings",
        default="/data/seventh-sense-rb3/labels/hrnet_settings.json",
    )
    return parser.parse_args()


def main() -> int:
    Gst.init(None)
    args = parse_args()
    agent = Rb3DeviceAgent(args)

    def stop(_signum: int, _frame: Any) -> None:
        agent.pipeline.send_event(Gst.Event.new_eos())

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    return agent.run()


if __name__ == "__main__":
    sys.exit(main())
