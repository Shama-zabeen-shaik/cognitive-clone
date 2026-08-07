"""Live RB3 Gen 2 adapter using an on-device agent over USB ADB.

The device agent performs camera capture, derivation, NPU inference, and frame
discard on the RB3. This host adapter receives scalar-only NDJSON and forwards
canonical feature events to the backend WebSocket channel. No pixel buffers or
pose coordinates cross ADB.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
from datetime import datetime, timezone
from typing import Any

try:
    from .capabilities import ADB_LIVE_CAPABILITIES
    from .metrics import Rb3Metrics
    from .models import RB3_MOCK_PAIRING_TOKEN, Rb3FeatureEvent, Rb3TransportMode
    from .transport import DirectBackendRb3Transport
except ImportError:
    from capabilities import ADB_LIVE_CAPABILITIES  # type: ignore[no-redef]
    from metrics import Rb3Metrics  # type: ignore[no-redef]
    from models import (  # type: ignore[no-redef]
        RB3_MOCK_PAIRING_TOKEN,
        Rb3FeatureEvent,
        Rb3TransportMode,
    )
    from transport import DirectBackendRb3Transport  # type: ignore[no-redef]

logger = logging.getLogger(__name__)

DEFAULT_REMOTE_AGENT = "/data/seventh-sense-rb3/rb3_device_agent.py"


def find_adb(explicit_path: str | None = None) -> str:
    candidates = [
        explicit_path,
        shutil.which("adb"),
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Android",
            "Sdk",
            "platform-tools",
            "adb.exe",
        ),
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    raise FileNotFoundError("adb executable not found; pass --adb-path")


class AdbRb3LiveAdapter:
    """Launch and bridge the scalar-only RB3 device agent."""

    def __init__(
        self,
        *,
        serial: str,
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
        device_id: str = "rb3gen2-live",
        adb_path: str | None = None,
        remote_agent: str = DEFAULT_REMOTE_AGENT,
        camera: int = 0,
        interval_seconds: float = 1.0,
        max_events: int = 0,
        pose_enabled: bool = True,
    ) -> None:
        self.serial = serial
        self.backend_url = backend_url
        self.device_id = device_id
        self.adb_path = find_adb(adb_path)
        self.remote_agent = remote_agent
        self.camera = camera
        self.interval_seconds = interval_seconds
        self.max_events = max_events
        self.pose_enabled = pose_enabled
        self._sequence = 0
        self._accepted_events = 0
        self._metrics = Rb3Metrics()
        self._transport = DirectBackendRb3Transport(
            device_id=device_id,
            device_name="Qualcomm RB3 Gen 2 Vision Kit (USB ADB live)",
            backend_url=backend_url,
            pairing_token=RB3_MOCK_PAIRING_TOKEN,
            transport_mode=Rb3TransportMode.direct_backend,
            capabilities=ADB_LIVE_CAPABILITIES,
        )

    async def _adb_output(self, *args: str) -> str:
        process = await asyncio.create_subprocess_exec(
            self.adb_path,
            "-s",
            self.serial,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            detail = stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"adb {' '.join(args)} failed: {detail}")
        return stdout.decode("utf-8", errors="replace").replace("\r", "").strip()

    async def probe(self) -> dict[str, str]:
        state = await self._adb_output("get-state")
        model = await self._adb_output(
            "shell", "tr -d '\\000' </proc/device-tree/model"
        )
        os_release = await self._adb_output(
            "shell", ". /etc/os-release; printf '%s' \"$PRETTY_NAME\""
        )
        if state != "device" or "RB3gen2" not in model:
            raise RuntimeError(
                f"ADB target {self.serial!r} is not the expected RB3 Gen 2: {model!r}"
            )
        return {"serial": self.serial, "model": model, "os": os_release}

    def _event_from_payload(self, payload: dict[str, Any]) -> Rb3FeatureEvent:
        self._sequence += 1
        brightness = max(0.0, min(1.0, float(payload["ambientBrightness"])))
        motion = max(0.0, min(1.0, float(payload["motionLoad"])))
        present = bool(payload.get("presenceDetected", False))
        present_ratio = max(
            0.0, min(1.0, float(payload.get("personPresentRatio", 0.0)))
        )
        quality = max(0.0, min(1.0, float(payload.get("quality", 0.0))))
        slouch = max(0.0, min(1.0, float(payload.get("slouchScore", 0.0))))
        head_forward = max(0.0, min(1.0, float(payload.get("headForwardScore", 0.0))))
        posture_variability = max(0.0, min(1.0, float(payload.get("postureVariability", 0.0))))
        person_count = max(0, min(20, int(payload.get("personCount", 0))))
        sound_value = payload.get("soundLevelDbfs")
        sound_level = (
            max(-120.0, min(0.0, float(sound_value)))
            if isinstance(sound_value, (int, float))
            else None
        )
        captured = bool(payload.get("frameCaptured", False))
        discarded = bool(payload.get("frameDiscarded", False))
        maturity = min(1.0, self._accepted_events / 60.0)

        return Rb3FeatureEvent(
            device_id=self.device_id,
            session_id=self._transport.session_id or "",
            session_token=self._transport.session_token or "",
            sequence_number=self._sequence,
            sample_timestamp=datetime.now(timezone.utc),
            transport_mode=Rb3TransportMode.direct_backend,
            ambient_lux=0.0,
            ambient_brightness=brightness,
            motion_load=motion,
            presence_detected=present,
            person_count=person_count,
            other_people_count=max(0, person_count - 1),
            person_count_confidence=max(
                0.0, min(1.0, float(payload.get("personCountConfidence", 0.0)))
            ),
            sound_level_dbfs=sound_level,
            sound_available=bool(payload.get("soundAvailable", False)) and sound_level is not None,
            sound_state=max(-1, min(1, int(payload.get("soundState", 0)))),
            ambient_light_state=max(-1, min(1, int(payload.get("ambientLightState", 0)))),
            sudden_movement_detected=bool(payload.get("suddenMovementDetected", False)),
            posture_state=max(0, min(2, int(payload.get("postureState", 0)))),
            same_state_duration_seconds=max(
                0.0, float(payload.get("sameStateDurationSeconds", 0.0))
            ),
            prolonged_state_detected=bool(payload.get("prolongedStateDetected", False)),
            person_present_ratio=present_ratio,
            slouch_score_mean=slouch,
            head_forward_score_mean=head_forward,
            posture_variability=posture_variability,
            restlessness_score=motion,
            away_from_desk_ratio=max(0.0, 1.0 - present_ratio),
            baseline_maturity=maturity,
            sample_coverage=1.0 if captured else 0.0,
            signal_freshness_ms=0,
            missingness_ratio=0.0 if captured else 1.0,
            confidence_score=quality,
            frame_captured=captured,
            frame_discarded=discarded,
            lens_obstructed=brightness < 0.01,
            capture_paused=False,
        )

    async def _read_stderr(self, stream: asyncio.StreamReader) -> None:
        while line := await stream.readline():
            logger.debug(
                "RB3 device agent: %s",
                line.decode("utf-8", errors="replace").rstrip(),
            )

    async def run(self) -> dict[str, Any]:
        identity = await self.probe()
        logger.info("Verified RB3 target: %s", identity)
        if not await self._transport.connect():
            raise ConnectionError(f"Unable to connect RB3 transport to {self.backend_url}")

        command = [
            self.adb_path,
            "-s",
            self.serial,
            "shell",
            "python3",
            self.remote_agent,
            "--camera",
            str(self.camera),
            "--interval",
            str(self.interval_seconds),
        ]
        if self.max_events:
            command.extend(("--max-events", str(self.max_events)))
        if not self.pose_enabled:
            command.append("--no-pose")

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        assert process.stdout is not None
        assert process.stderr is not None
        stderr_task = asyncio.create_task(self._read_stderr(process.stderr))
        ready = False
        ignored_lines = 0

        try:
            while line := await process.stdout.readline():
                text = line.decode("utf-8", errors="replace").strip()
                if not text.startswith("{"):
                    ignored_lines += 1
                    continue
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    ignored_lines += 1
                    continue
                frame_type = payload.get("type")
                if frame_type == "ready":
                    ready = True
                    logger.info("RB3 device agent ready: %s", payload)
                    continue
                if frame_type == "error":
                    raise RuntimeError(f"RB3 device agent error: {payload}")
                if frame_type != "rb3_device_features":
                    continue
                if not payload.get("frameDiscardInvariantHolds", False):
                    raise RuntimeError("RB3 device frame-discard invariant failed")
                if not (
                    payload.get("frameCaptured", False)
                    and payload.get("frameDiscarded", False)
                ):
                    logger.debug("Skipping RB3 feature frame before camera warm-up")
                    continue

                event = self._event_from_payload(payload)
                if event.frame_captured:
                    self._metrics.record_frame_captured()
                if event.frame_discarded:
                    self._metrics.record_frame_discarded()
                started = datetime.now(timezone.utc)
                acknowledged = await self._transport.send_feature_event(event)
                latency_ms = int(
                    (datetime.now(timezone.utc) - started).total_seconds() * 1000
                )
                self._metrics.record_event_latency(latency_ms)
                if acknowledged:
                    self._accepted_events += 1
                    self._metrics.record_event_acked()
                if self._sequence % 30 == 0:
                    await self._transport.send_heartbeat(
                        queue_size=self._transport._queue.active_count,
                        capture_paused=False,
                    )

            return_code = await process.wait()
            if return_code != 0:
                raise RuntimeError(f"RB3 device agent exited with code {return_code}")
            if not ready:
                raise RuntimeError("RB3 device agent exited before readiness")
        finally:
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
            stderr_task.cancel()
            await self._transport.disconnect()

        summary = self._metrics.summary()
        summary["device"] = identity
        summary["device_events_accepted"] = self._accepted_events
        summary["native_log_lines_ignored"] = ignored_lines
        return summary
