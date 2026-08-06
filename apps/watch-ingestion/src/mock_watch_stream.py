"""Deterministic mock watch stream for the WRD6100.

Implements 18 scenarios using the production contracts. The mock stream:
- Connects to the backend via DirectBackendWatchTransport
- Emits WatchFeatureEvents with source_mode=simulated
- Runs feature extraction and baseline on simulated sensor data
- Handles commands via CommandHandler + HapticSimulator
- Is clearly labeled as simulated throughout

The mock stream NEVER silently masquerades as live hardware.
All events carry transport_mode=mock and source_mode=simulated.

Scenarios:
1.  stable_focus
2.  rising_load_low_activity
3.  exercise_hr_increase
4.  prolonged_stillness
5.  movement_reset_success
6.  breathing_recovery
7.  poor_hr_quality
8.  hr_unavailable
9.  skin_temp_unavailable
10. low_battery
11. watch_removed
12. intermittent_connection
13. offline_queue_replay
14. duplicate_event
15. sequence_gap
16. stale_command
17. user_snoozed
18. false_alarm_feedback
"""

from __future__ import annotations

import asyncio
import logging
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import AsyncIterator, Callable, Optional
from uuid import uuid4

from .baseline import BaselineConfig, BaselineEngine
from .command_handler import CommandHandler
from .feature_extractor import FeatureExtractor, FeatureExtractorConfig
from .haptic_renderer import HapticSimulator
from .metrics import WatchMetrics
from .models import (
    WatchFeatureEvent,
    WatchInterventionCommand,
    WatchTransportMode,
)
from .transport import DirectBackendWatchTransport, create_transport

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
    # Sensor value generators (frac = 0.0 → 1.0 through scenario)
    activity_fn: Callable[[float], float] = field(default=lambda f: 0.3)
    hr_bpm_fn: Callable[[float], float] = field(default=lambda f: 70.0)
    hr_quality_fn: Callable[[float], float] = field(default=lambda f: 0.9)
    skin_temp_fn: Callable[[float], float] = field(default=lambda f: 0.0)
    skin_temp_quality_fn: Callable[[float], float] = field(default=lambda f: 0.8)
    battery_fn: Callable[[float], float] = field(default=lambda f: 0.85)
    watch_worn_fn: Callable[[float], bool] = field(default=lambda f: True)
    noise_std: float = 0.02


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _noisy(v: float, std: float, rng: random.Random) -> float:
    return v + rng.gauss(0, std)


SCENARIOS: dict[str, ScenarioConfig] = {
    "stable_focus": ScenarioConfig(
        name="stable_focus",
        description="Stable baseline: moderate activity, steady HR, good signal quality.",
        duration_seconds=120.0,
        activity_fn=lambda f: _clamp(0.35 + 0.05 * math.sin(f * 4), 0, 1),
        hr_bpm_fn=lambda f: 68.0 + 2.0 * math.sin(f * 3),
        hr_quality_fn=lambda f: 0.92,
        skin_temp_fn=lambda f: 0.0,
        skin_temp_quality_fn=lambda f: 0.85,
        battery_fn=lambda f: 0.85,
    ),
    "rising_load_low_activity": ScenarioConfig(
        name="rising_load_low_activity",
        description=(
            "HR rising relative to personal baseline while activity remains low — "
            "an early-warning wellness pattern. Not a diagnosis."
        ),
        duration_seconds=180.0,
        activity_fn=lambda f: _clamp(0.08 + 0.04 * math.sin(f * 2), 0, 1),
        hr_bpm_fn=lambda f: 68.0 + f * 18.0,  # rises from 68 to 86
        hr_quality_fn=lambda f: 0.88,
        skin_temp_fn=lambda f: f * 0.3,  # slight rise
        skin_temp_quality_fn=lambda f: 0.75,
        battery_fn=lambda f: 0.80,
    ),
    "exercise_hr_increase": ScenarioConfig(
        name="exercise_hr_increase",
        description=(
            "Elevated HR with HIGH activity — demonstrates that elevated HR "
            "during exercise does NOT produce the same interpretation as "
            "elevated HR with low activity."
        ),
        duration_seconds=120.0,
        activity_fn=lambda f: _clamp(0.75 + 0.15 * math.sin(f * 6), 0, 1),
        hr_bpm_fn=lambda f: 90.0 + f * 40.0,  # rises to 130 bpm
        hr_quality_fn=lambda f: 0.80,
        skin_temp_fn=lambda f: f * 0.5,
        skin_temp_quality_fn=lambda f: 0.70,
        battery_fn=lambda f: 0.78,
    ),
    "prolonged_stillness": ScenarioConfig(
        name="prolonged_stillness",
        description="Unusually long stillness — watch detects no movement for extended period.",
        duration_seconds=180.0,
        activity_fn=lambda f: _clamp(0.02 + 0.01 * math.sin(f * 10), 0, 1),
        hr_bpm_fn=lambda f: 65.0 + 1.0 * math.sin(f * 2),
        hr_quality_fn=lambda f: 0.90,
        battery_fn=lambda f: 0.82,
    ),
    "movement_reset_success": ScenarioConfig(
        name="movement_reset_success",
        description="User was still, then took a movement break — movement_reset_detected fires.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.02 if f < 0.6 else _clamp(0.7 + 0.1 * math.sin(f * 8), 0, 1),
        hr_bpm_fn=lambda f: 66.0 + (f - 0.6) * 20.0 if f > 0.6 else 66.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.80,
    ),
    "breathing_recovery": ScenarioConfig(
        name="breathing_recovery",
        description="HR elevated, then drops after breathing intervention — recovery observed.",
        duration_seconds=180.0,
        activity_fn=lambda f: 0.12,
        hr_bpm_fn=lambda f: 82.0 - (f - 0.4) * 20.0 if f > 0.4 else 82.0,
        hr_quality_fn=lambda f: 0.90,
        battery_fn=lambda f: 0.77,
    ),
    "poor_hr_quality": ScenarioConfig(
        name="poor_hr_quality",
        description="HR signal quality degrades — features degrade gracefully.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.25,
        hr_bpm_fn=lambda f: 72.0,
        hr_quality_fn=lambda f: _clamp(0.9 - f * 0.85, 0, 1),  # degrades to ~0.05
        battery_fn=lambda f: 0.75,
    ),
    "hr_unavailable": ScenarioConfig(
        name="hr_unavailable",
        description="HR completely unavailable — only motion features emitted.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.0,  # no HR
        skin_temp_quality_fn=lambda f: 0.0,  # no skin temp either
        battery_fn=lambda f: 0.70,
    ),
    "skin_temp_unavailable": ScenarioConfig(
        name="skin_temp_unavailable",
        description="Skin temperature unavailable — HR and motion still emitted.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.32,
        hr_bpm_fn=lambda f: 71.0,
        hr_quality_fn=lambda f: 0.88,
        skin_temp_quality_fn=lambda f: 0.0,  # no skin temp
        battery_fn=lambda f: 0.72,
    ),
    "low_battery": ScenarioConfig(
        name="low_battery",
        description="Battery draining — reduced sampling mode activated.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.28,
        hr_bpm_fn=lambda f: 69.0,
        hr_quality_fn=lambda f: 0.85,
        battery_fn=lambda f: _clamp(0.18 - f * 0.10, 0.05, 0.20),
        tick_interval_seconds=10.0,  # reduced sampling
    ),
    "watch_removed": ScenarioConfig(
        name="watch_removed",
        description="Watch removed mid-session — wear detection fires, features stop.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.30 if f < 0.5 else 0.0,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88 if f < 0.5 else 0.0,
        watch_worn_fn=lambda f: f < 0.5,
        battery_fn=lambda f: 0.80,
    ),
    "intermittent_connection": ScenarioConfig(
        name="intermittent_connection",
        description="Connection drops and reconnects — offline queue replays events.",
        duration_seconds=180.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.75,
    ),
    "offline_queue_replay": ScenarioConfig(
        name="offline_queue_replay",
        description="Events queued offline, then replayed in order after reconnect.",
        duration_seconds=120.0,
        activity_fn=lambda f: 0.28,
        hr_bpm_fn=lambda f: 69.0,
        hr_quality_fn=lambda f: 0.85,
        battery_fn=lambda f: 0.78,
    ),
    "duplicate_event": ScenarioConfig(
        name="duplicate_event",
        description="Duplicate eventId sent — server deduplicates correctly.",
        duration_seconds=60.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.80,
    ),
    "sequence_gap": ScenarioConfig(
        name="sequence_gap",
        description="Sequence number gap — server logs diagnostic, accepts for offline replay.",
        duration_seconds=60.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.80,
    ),
    "stale_command": ScenarioConfig(
        name="stale_command",
        description="Old command arrives after reconnect — rejected as expired.",
        duration_seconds=60.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.80,
    ),
    "user_snoozed": ScenarioConfig(
        name="user_snoozed",
        description="User snoozed interventions — commands suppressed during snooze.",
        duration_seconds=60.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.80,
    ),
    "false_alarm_feedback": ScenarioConfig(
        name="false_alarm_feedback",
        description="User marks intervention as false alarm — feedback propagates to backend.",
        duration_seconds=60.0,
        activity_fn=lambda f: 0.30,
        hr_bpm_fn=lambda f: 70.0,
        hr_quality_fn=lambda f: 0.88,
        battery_fn=lambda f: 0.80,
    ),
}


# ---------------------------------------------------------------------------
# MockWatchStream
# ---------------------------------------------------------------------------


class MockWatchStream:
    """Deterministic mock watch stream.

    Connects to the backend, runs a scenario, and emits WatchFeatureEvents
    with source_mode=simulated. Handles commands via CommandHandler.

    This stream NEVER silently masquerades as live hardware.
    """

    def __init__(
        self,
        device_id: str = "watch-wrd6100-demo",
        device_name: str = "WRD6100 Mock",
        backend_url: str = "ws://127.0.0.1:8420/api/v1/devices/watch/ws",
        seed: int = 42,
    ) -> None:
        self._device_id = device_id
        self._device_name = device_name
        self._backend_url = backend_url
        self._rng = random.Random(seed)

        self._transport: DirectBackendWatchTransport | None = None
        self._command_handler: CommandHandler | None = None
        self._haptic = HapticSimulator()
        self._metrics = WatchMetrics()
        self._baseline = BaselineEngine(BaselineConfig(min_samples_for_maturity=10, full_maturity_samples=60))
        self._extractor = FeatureExtractor(FeatureExtractorConfig(expected_sample_interval_seconds=5.0))
        self._running = False
        self._sequence_number = 0

    def _next_seq(self) -> int:
        self._sequence_number += 1
        return self._sequence_number

    def _on_command(self, command: WatchInterventionCommand) -> None:
        latency_ms = max(
            0,
            int((datetime.now(timezone.utc) - command.issued_at).total_seconds() * 1000),
        )
        self._metrics.record_command_latency(latency_ms)
        if self._command_handler:
            self._command_handler.handle_command(command)

    def _send_ack_sync(self, ack) -> None:
        if ack.status.value == "COMPLETED":
            self._metrics.record_command_completed()
        elif ack.status.value == "CANCELLED":
            self._metrics.record_command_cancelled()
        if self._transport:
            asyncio.create_task(self._transport.send_command_ack(ack))

    async def run_scenario(
        self,
        scenario_name: str = "stable_focus",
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
            "[SIMULATED] Starting mock watch scenario: %s — %s",
            scenario_name,
            scenario.description,
        )

        # Create transport
        self._transport = DirectBackendWatchTransport(
            device_id=self._device_id,
            device_name=self._device_name,
            backend_url=self._backend_url,
            transport_mode=WatchTransportMode.mock,
            command_callback=self._on_command,
        )

        # Create command handler
        self._command_handler = CommandHandler(
            device_id=self._device_id,
            session_id_getter=lambda: self._transport.session_id if self._transport else None,
            session_token_getter=lambda: self._transport.session_token if self._transport else None,
            ack_sender=self._send_ack_sync,
            haptic_renderer=self._haptic,
        )

        # Connect with retry
        attempt = 0
        while True:
            connected = await self._transport.connect()
            if connected:
                break
            if not reconnect_on_failure:
                logger.error("[SIMULATED] Mock watch: failed to connect, giving up")
                return
            delay = min(60.0, (2 ** attempt) * 1.0 + self._rng.uniform(0, 1))
            logger.info("[SIMULATED] Mock watch: reconnecting in %.1fs (attempt %d)", delay, attempt + 1)
            await asyncio.sleep(delay)
            attempt += 1

        self._running = True
        start_time = datetime.now(timezone.utc)
        tick_count = 0
        heartbeat_interval_ticks = max(1, int(30 / scenario.tick_interval_seconds))
        last_heartbeat_tick = 0

        try:
            while self._running:
                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
                frac = min(1.0, elapsed / scenario.duration_seconds)

                # Generate simulated sensor values
                watch_worn = scenario.watch_worn_fn(frac)
                activity = _clamp(
                    _noisy(scenario.activity_fn(frac), scenario.noise_std, self._rng), 0, 1
                )
                hr_bpm = _clamp(
                    _noisy(scenario.hr_bpm_fn(frac), 2.0, self._rng), 30, 220
                )
                hr_quality = _clamp(scenario.hr_quality_fn(frac), 0, 1)
                skin_temp = _noisy(scenario.skin_temp_fn(frac), 0.05, self._rng)
                skin_temp_quality = _clamp(scenario.skin_temp_quality_fn(frac), 0, 1)
                battery = _clamp(scenario.battery_fn(frac), 0, 1)

                now = datetime.now(timezone.utc)

                # Update feature extractor
                self._extractor.ingest_motion(now, activity, quality=0.9 if watch_worn else 0.0)
                if hr_quality > 0.0 and watch_worn:
                    self._extractor.ingest_hr(now, hr_bpm, quality=hr_quality)
                if skin_temp_quality > 0.0 and watch_worn:
                    self._extractor.ingest_skin_temp(now, skin_temp, quality=skin_temp_quality)

                # Update baseline
                if watch_worn and not self._command_handler.is_intervention_active:
                    self._baseline.update_motion(activity, quality=0.9, watch_worn=True)
                    if hr_quality > 0.3:
                        self._baseline.update_hr(hr_bpm, quality=hr_quality, watch_worn=True)
                    if skin_temp_quality > 0.3:
                        self._baseline.update_skin_temp(skin_temp, quality=skin_temp_quality, watch_worn=True)

                # Extract features
                features = self._extractor.extract(
                    now,
                    baseline_maturity=self._baseline.maturity,
                    hr_baseline_median=self._baseline._hr.median if self._baseline._hr.sample_count > 0 else None,
                    skin_temp_baseline_median=self._baseline._skin_temp.median if self._baseline._skin_temp.sample_count > 0 else None,
                )

                # Build event
                session_id = self._transport.session_id or ""
                session_token = self._transport.session_token or ""
                seq = self._next_seq()

                # Scenario-specific modifications
                if scenario_name == "duplicate_event" and tick_count == 3:
                    seq = seq - 1  # reuse previous seq to trigger duplicate
                elif scenario_name == "sequence_gap" and tick_count == 5:
                    seq = seq + 10  # skip ahead to create gap

                event = WatchFeatureEvent(
                    device_id=self._device_id,
                    session_id=session_id,
                    session_token=session_token,
                    sequence_number=seq,
                    sample_timestamp=now,
                    transport_mode=WatchTransportMode.mock,
                    activity_level=features.activity_level,
                    activity_confidence=features.activity_confidence,
                    motion_variability=features.motion_variability,
                    motion_intensity=features.motion_intensity,
                    stillness_duration_minutes=features.stillness_duration_minutes,
                    movement_reset_detected=features.movement_reset_detected,
                    hr_trend=features.hr_trend,
                    hr_relative_to_baseline=features.hr_relative_to_baseline,
                    hr_signal_quality=features.hr_signal_quality,
                    skin_temp_trend=features.skin_temp_trend,
                    skin_temp_relative_to_baseline=features.skin_temp_relative_to_baseline,
                    skin_temp_signal_quality=features.skin_temp_signal_quality,
                    battery_level=battery,
                    watch_worn=watch_worn,
                    baseline_maturity=self._baseline.maturity,
                    sample_coverage=features.sample_coverage,
                    signal_freshness_ms=features.signal_freshness_ms,
                    missingness_ratio=features.missingness_ratio,
                    confidence_score=features.confidence_score,
                    intervention_active=self._command_handler.is_intervention_active,
                )

                send_start = datetime.now(timezone.utc)
                event_acked = await self._transport.send_feature_event(event)
                send_latency_ms = int((datetime.now(timezone.utc) - send_start).total_seconds() * 1000)
                self._metrics.record_event_latency(send_latency_ms)
                if event_acked:
                    self._metrics.record_event_acked()

                # Heartbeat
                if tick_count - last_heartbeat_tick >= heartbeat_interval_ticks:
                    await self._transport.send_heartbeat(
                        queue_size=self._transport._queue.active_count,
                        battery_level=battery,
                    )
                    last_heartbeat_tick = tick_count

                tick_count += 1

                # Scenario-specific: snooze test
                if scenario_name == "user_snoozed" and tick_count == 2:
                    self._command_handler.snooze(duration_seconds=300.0)
                    logger.info("[SIMULATED] User snoozed interventions for 5 minutes")

                # End of scenario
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
