"""Deterministic mock RB3 Vision Kit stream.

Implements scenarios using the production contracts. The mock stream:
- Connects to the backend via DirectBackendRb3Transport
- Runs FramePipeline.process() each tick (capture -> derive -> discard)
- Runs FeatureExtractor + BaselineEngine on the derived (never raw) samples
- Emits Rb3FeatureEvents with source_mode=simulated
- Handles control commands via CommandHandler
- Is clearly labeled as simulated throughout

The mock stream NEVER silently masquerades as live hardware, and never
creates, stores, or transmits image/video data — see frame_pipeline.py for
the capture->derive->discard architecture this stream exercises.

Scenarios:
1.  stable_desk_work          — steady lighting, low motion, person present
2.  rising_slouch_low_light   — slouch score rises as ambient light drops
3.  bright_room_high_motion   — bright room, high motion/restlessness
4.  person_leaves_desk        — presence drops mid-session
5.  person_returns            — presence returns after being away
6.  lens_obstructed            — near-zero lux -> lens-obstruction heuristic fires
7.  low_confidence_no_presence — no one present, confidence stays low
8.  capture_paused_by_user     — user pauses capture mid-session
9.  intermittent_connection    — connection drops and reconnects
10. offline_queue_replay       — events queued offline, replayed in order
11. duplicate_event            — duplicate eventId sent — server deduplicates
12. sequence_gap               — sequence number gap — server accepts for replay
13. recalibrate_baseline_command — RECALIBRATE_BASELINE command resets baseline
"""

from __future__ import annotations

import asyncio
import logging
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

try:
    from .baseline import BaselineConfig, BaselineEngine
    from .command_handler import CommandHandler
    from .feature_extractor import FeatureExtractor, FeatureExtractorConfig
    from .frame_pipeline import FramePipeline, FramePipelineConfig
    from .metrics import Rb3Metrics
    from .models import Rb3ControlCommand, Rb3FeatureEvent, Rb3TransportMode
    from .transport import DirectBackendRb3Transport
except ImportError:
    from baseline import BaselineConfig, BaselineEngine  # type: ignore[no-redef]
    from command_handler import CommandHandler  # type: ignore[no-redef]
    from feature_extractor import FeatureExtractor, FeatureExtractorConfig  # type: ignore[no-redef]
    from frame_pipeline import FramePipeline, FramePipelineConfig  # type: ignore[no-redef]
    from metrics import Rb3Metrics  # type: ignore[no-redef]
    from models import Rb3ControlCommand, Rb3FeatureEvent, Rb3TransportMode  # type: ignore[no-redef]
    from transport import DirectBackendRb3Transport  # type: ignore[no-redef]

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Scenario definitions
# ---------------------------------------------------------------------------


@dataclass
class ScenarioConfig:
    name: str
    description: str
    duration_seconds: float
    tick_interval_seconds: float = 5.0
    # Raw synthetic signal generators (frac = 0.0 -> 1.0 through scenario)
    lux_fn: Callable[[float], float] = field(default=lambda f: 320.0)
    motion_fn: Callable[[float], float] = field(default=lambda f: 0.1)
    presence_fn: Callable[[float], float] = field(default=lambda f: 0.9)
    posture_proxy_fn: Callable[[float], float] = field(default=lambda f: 0.2)
    noise_std: float = 0.02


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _noisy(v: float, std: float, rng: random.Random) -> float:
    return v + rng.gauss(0, std)


SCENARIOS: dict[str, ScenarioConfig] = {
    "stable_desk_work": ScenarioConfig(
        name="stable_desk_work",
        description="Steady lighting, low motion, person present — stable baseline.",
        duration_seconds=120.0,
        lux_fn=lambda f: 320.0 + 10.0 * math.sin(f * 4),
        motion_fn=lambda f: _clamp(0.10 + 0.03 * math.sin(f * 5), 0, 1),
        presence_fn=lambda f: 0.95,
        posture_proxy_fn=lambda f: _clamp(0.20 + 0.05 * math.sin(f * 3), 0, 1),
    ),
    "rising_slouch_low_light": ScenarioConfig(
        name="rising_slouch_low_light",
        description=(
            "Ambient light gradually drops while the posture-proxy score rises — "
            "an early-warning environmental pattern. Not a diagnosis."
        ),
        duration_seconds=180.0,
        lux_fn=lambda f: 300.0 - f * 220.0,  # 300 -> 80 lux
        motion_fn=lambda f: 0.08,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: _clamp(0.2 + f * 0.5, 0, 1),  # 0.2 -> 0.7
    ),
    "bright_room_high_motion": ScenarioConfig(
        name="bright_room_high_motion",
        description="Bright room with high motion/restlessness — different context than low-light slouch.",
        duration_seconds=120.0,
        lux_fn=lambda f: 500.0,
        motion_fn=lambda f: _clamp(0.6 + 0.2 * math.sin(f * 8), 0, 1),
        presence_fn=lambda f: 0.92,
        posture_proxy_fn=lambda f: 0.25,
    ),
    "person_leaves_desk": ScenarioConfig(
        name="person_leaves_desk",
        description="Person present, then leaves partway through — presence drops.",
        duration_seconds=120.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1 if f < 0.5 else 0.02,
        presence_fn=lambda f: 0.9 if f < 0.5 else 0.05,
        posture_proxy_fn=lambda f: 0.2 if f < 0.5 else 0.0,
    ),
    "person_returns": ScenarioConfig(
        name="person_returns",
        description="Person away, then returns to the desk — presence recovers.",
        duration_seconds=120.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.02 if f < 0.5 else 0.15,
        presence_fn=lambda f: 0.05 if f < 0.5 else 0.9,
        posture_proxy_fn=lambda f: 0.0 if f < 0.5 else 0.2,
    ),
    "lens_obstructed": ScenarioConfig(
        name="lens_obstructed",
        description="Near-zero lux reading throughout — lens-obstruction heuristic fires.",
        duration_seconds=60.0,
        lux_fn=lambda f: 0.1,
        motion_fn=lambda f: 0.0,
        presence_fn=lambda f: 0.0,
        posture_proxy_fn=lambda f: 0.0,
    ),
    "low_confidence_no_presence": ScenarioConfig(
        name="low_confidence_no_presence",
        description="No one present for the whole session — confidence stays low throughout.",
        duration_seconds=90.0,
        lux_fn=lambda f: 280.0,
        motion_fn=lambda f: 0.01,
        presence_fn=lambda f: 0.02,
        posture_proxy_fn=lambda f: 0.0,
    ),
    "capture_paused_by_user": ScenarioConfig(
        name="capture_paused_by_user",
        description="User issues PAUSE_CAPTURE mid-session — feature emission stops until resumed.",
        duration_seconds=90.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: 0.2,
    ),
    "intermittent_connection": ScenarioConfig(
        name="intermittent_connection",
        description="Connection drops and reconnects — offline queue replays events.",
        duration_seconds=120.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: 0.2,
    ),
    "offline_queue_replay": ScenarioConfig(
        name="offline_queue_replay",
        description="Events queued offline, then replayed in order after reconnect.",
        duration_seconds=90.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: 0.2,
    ),
    "duplicate_event": ScenarioConfig(
        name="duplicate_event",
        description="Duplicate eventId sent — server deduplicates correctly.",
        duration_seconds=60.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: 0.2,
    ),
    "sequence_gap": ScenarioConfig(
        name="sequence_gap",
        description="Sequence number gap — server logs diagnostic, accepts for offline replay.",
        duration_seconds=60.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: 0.2,
    ),
    "recalibrate_baseline_command": ScenarioConfig(
        name="recalibrate_baseline_command",
        description="RECALIBRATE_BASELINE command arrives mid-session — baseline resets.",
        duration_seconds=90.0,
        lux_fn=lambda f: 300.0,
        motion_fn=lambda f: 0.1,
        presence_fn=lambda f: 0.9,
        posture_proxy_fn=lambda f: 0.2,
    ),
}


# ---------------------------------------------------------------------------
# MockRb3Stream
# ---------------------------------------------------------------------------


class MockRb3Stream:
    """Deterministic mock RB3 stream.

    Connects to the backend, runs a scenario, and emits Rb3FeatureEvents
    with source_mode=simulated. Handles control commands via CommandHandler.

    This stream NEVER silently masquerades as live hardware, and never
    creates, stores, or transmits raw frame/image data.
    """

    def __init__(
        self,
        device_id: str = "rb3-vision-demo",
        device_name: str = "RB3 Gen 2 Vision Kit Mock",
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
        seed: int = 42,
    ) -> None:
        self._device_id = device_id
        self._device_name = device_name
        self._backend_url = backend_url
        self._rng = random.Random(seed)

        self._transport: DirectBackendRb3Transport | None = None
        self._command_handler: CommandHandler | None = None
        self._pipeline = FramePipeline(FramePipelineConfig())
        self._metrics = Rb3Metrics()
        self._baseline = BaselineEngine(BaselineConfig(min_samples_for_maturity=10, full_maturity_samples=60))
        self._extractor = FeatureExtractor(FeatureExtractorConfig(expected_sample_interval_seconds=5.0))
        self._running = False
        self._sequence_number = 0
        self._capture_paused = False

    def _next_seq(self) -> int:
        self._sequence_number += 1
        return self._sequence_number

    def _on_command(self, command: Rb3ControlCommand) -> None:
        if self._command_handler:
            self._command_handler.handle_command(command)

    def _send_ack_sync(self, ack) -> None:
        if self._transport:
            asyncio.create_task(self._transport.send_command_ack(ack))

    def _on_pause_capture(self) -> None:
        self._capture_paused = True

    def _on_resume_capture(self) -> None:
        self._capture_paused = False

    def _on_recalibrate_baseline(self) -> None:
        self._baseline.reset()

    async def run_scenario(
        self,
        scenario_name: str = "stable_desk_work",
        reconnect_on_failure: bool = True,
    ) -> None:
        """Run a named scenario end-to-end."""
        scenario = SCENARIOS.get(scenario_name)
        if scenario is None:
            raise ValueError(
                f"Unknown scenario: {scenario_name!r}. "
                f"Available: {sorted(SCENARIOS.keys())}"
            )

        logger.info(
            "[SIMULATED] Starting mock RB3 scenario: %s — %s",
            scenario_name,
            scenario.description,
        )

        self._transport = DirectBackendRb3Transport(
            device_id=self._device_id,
            device_name=self._device_name,
            backend_url=self._backend_url,
            transport_mode=Rb3TransportMode.mock,
            command_callback=self._on_command,
        )

        self._command_handler = CommandHandler(
            device_id=self._device_id,
            session_id_getter=lambda: self._transport.session_id if self._transport else None,
            session_token_getter=lambda: self._transport.session_token if self._transport else None,
            ack_sender=self._send_ack_sync,
            on_pause_capture=self._on_pause_capture,
            on_resume_capture=self._on_resume_capture,
            on_recalibrate_baseline=self._on_recalibrate_baseline,
        )

        attempt = 0
        while True:
            connected = await self._transport.connect()
            if connected:
                break
            if not reconnect_on_failure:
                logger.error("[SIMULATED] Mock RB3: failed to connect, giving up")
                return
            delay = min(60.0, (2 ** attempt) * 1.0 + self._rng.uniform(0, 1))
            logger.info("[SIMULATED] Mock RB3: reconnecting in %.1fs (attempt %d)", delay, attempt + 1)
            await asyncio.sleep(delay)
            attempt += 1

        self._running = True
        start_time = datetime.now(timezone.utc)
        tick_count = 0
        heartbeat_interval = 30
        last_heartbeat_tick = 0

        try:
            while self._running:
                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
                frac = min(1.0, elapsed / scenario.duration_seconds)

                lux_raw = max(0.0, _noisy(scenario.lux_fn(frac), 5.0, self._rng))
                motion_raw = _clamp(_noisy(scenario.motion_fn(frac), scenario.noise_std, self._rng), 0, 1)
                presence_raw = _clamp(_noisy(scenario.presence_fn(frac), scenario.noise_std, self._rng), 0, 1)
                posture_raw = _clamp(_noisy(scenario.posture_proxy_fn(frac), scenario.noise_std, self._rng), 0, 1)

                now = datetime.now(timezone.utc)

                lens_obstructed = self._pipeline.detect_lens_obstruction(lux_raw)

                if not self._capture_paused:
                    derived, frame_captured, frame_discarded = self._pipeline.process(
                        lux_raw, motion_raw, presence_raw, posture_raw, now
                    )
                    self._metrics.record_frame_captured()
                    self._metrics.record_frame_discarded()

                    self._extractor.ingest(
                        now,
                        ambient_lux=derived.ambient_lux,
                        motion_load=derived.motion_load,
                        presence_detected=derived.presence_detected,
                        person_present_ratio=derived.person_present_ratio,
                        slouch_score=derived.slouch_score,
                        head_forward_score=derived.head_forward_score,
                        restlessness_score=derived.restlessness_score,
                        quality=derived.confidence,
                    )

                    if derived.confidence > 0.3:
                        self._baseline.update_lux(derived.ambient_lux, confidence=derived.confidence)
                        self._baseline.update_motion(derived.motion_load, confidence=derived.confidence)
                        self._baseline.update_slouch(derived.slouch_score, confidence=derived.confidence)
                else:
                    frame_captured = False
                    frame_discarded = False

                features = self._extractor.extract(now)

                session_id = self._transport.session_id or ""
                session_token = self._transport.session_token or ""
                seq = self._next_seq()

                if scenario_name == "duplicate_event" and tick_count == 3:
                    seq = seq - 1
                elif scenario_name == "sequence_gap" and tick_count == 5:
                    seq = seq + 10

                event = Rb3FeatureEvent(
                    device_id=self._device_id,
                    session_id=session_id,
                    session_token=session_token,
                    sequence_number=seq,
                    sample_timestamp=now,
                    transport_mode=Rb3TransportMode.mock,
                    ambient_lux=features.ambient_lux,
                    motion_load=features.motion_load,
                    presence_detected=features.presence_detected,
                    person_present_ratio=features.person_present_ratio,
                    slouch_score_mean=features.slouch_score_mean,
                    head_forward_score_mean=features.head_forward_score_mean,
                    posture_variability=features.posture_variability,
                    restlessness_score=features.restlessness_score,
                    away_from_desk_ratio=features.away_from_desk_ratio,
                    baseline_maturity=self._baseline.maturity,
                    sample_coverage=features.sample_coverage,
                    signal_freshness_ms=features.signal_freshness_ms,
                    missingness_ratio=features.missingness_ratio,
                    confidence_score=features.confidence_score,
                    frame_captured=frame_captured,
                    frame_discarded=frame_discarded,
                    lens_obstructed=lens_obstructed,
                    capture_paused=self._capture_paused,
                )

                send_start = datetime.now(timezone.utc)
                acknowledged = await self._transport.send_feature_event(event)
                send_latency_ms = int((datetime.now(timezone.utc) - send_start).total_seconds() * 1000)
                self._metrics.record_event_latency(send_latency_ms)
                if acknowledged:
                    self._metrics.record_event_acked()

                if tick_count - last_heartbeat_tick >= heartbeat_interval:
                    await self._transport.send_heartbeat(
                        queue_size=self._transport._queue.active_count,
                        capture_paused=self._capture_paused,
                    )
                    last_heartbeat_tick = tick_count

                tick_count += 1

                if frac >= 1.0:
                    logger.info("[SIMULATED] Scenario %s complete after %d ticks", scenario_name, tick_count)
                    break

                await asyncio.sleep(scenario.tick_interval_seconds)

        finally:
            self._running = False
            if self._transport:
                await self._transport.disconnect()

    def stop(self) -> None:
        self._running = False

    def metrics_summary(self) -> dict:
        return self._metrics.summary()
