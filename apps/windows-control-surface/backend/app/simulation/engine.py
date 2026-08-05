"""Scenario playback engine — drives the live inference/dashboard loop with
simulated device events before real hardware integration exists (see
docs/demo-mode-vs-live-mode.md). Deterministic given a seed."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

import numpy as np
import yaml

from app.core.paths import backend_config_dir
from app.schemas.events import DeviceType, LiveSignalEvent, SourceMode
from app.simulation.scenarios import build_tick_events

logger = logging.getLogger(__name__)

TICK_SECONDS = 5


def load_scenario_config() -> dict:
    with open(backend_config_dir() / "simulation_scenarios.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def get_scenario_meta(scenario_key: str) -> dict:
    config = load_scenario_config()
    for s in config["scenarios"]:
        if s["key"] == scenario_key:
            return s
    raise ValueError(f"Unknown scenario '{scenario_key}'. Available: {[s['key'] for s in config['scenarios']]}")


class SimulationEngine:
    def __init__(self) -> None:
        self.running = False
        self.scenario_key: str | None = None
        self.seed: int | None = None
        self.elapsed_seconds = 0
        self.speed_multiplier = 20.0
        self._task: asyncio.Task | None = None

    def status(self) -> dict:
        return {
            "running": self.running,
            "scenario": self.scenario_key,
            "elapsed_seconds": self.elapsed_seconds,
            "seed": self.seed,
            "speed_multiplier": self.speed_multiplier,
        }

    async def start(self, scenario_key: str, seed: int | None = None, speed_multiplier: float = 20.0) -> None:
        if self.running:
            await self.stop()
        scenario_meta = get_scenario_meta(scenario_key)
        default_seed = load_scenario_config().get("default_seed", 7)
        self.scenario_key = scenario_key
        self.seed = seed if seed is not None else default_seed
        self.speed_multiplier = max(0.1, speed_multiplier)
        self.elapsed_seconds = 0
        self.running = True
        self._task = asyncio.create_task(self._run(scenario_meta))

    async def stop(self) -> None:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self, scenario_meta: dict) -> None:
        from app.services.live_state import get_live_state_service

        live = get_live_state_service()
        live.reset()
        rng = np.random.default_rng(self.seed)
        duration = scenario_meta["duration_seconds"]
        t = 0
        try:
            while t <= duration and self.running:
                frac = min(1.0, t / duration)
                raw_events = build_tick_events(self.scenario_key, frac, rng)
                now = datetime.now(UTC)
                events = [
                    LiveSignalEvent(
                        device_id=e["device_id"],
                        device_type=DeviceType(e["device_type"]),
                        timestamp=now,
                        signal_type=e["signal_type"],
                        value=e["value"],
                        unit=e.get("unit"),
                        source_mode=SourceMode.simulated,
                        metadata={"scenario": self.scenario_key, "elapsed_seconds": t},
                    )
                    for e in raw_events
                ]
                await live.ingest_events(events)
                self.elapsed_seconds = t
                t += TICK_SECONDS
                await asyncio.sleep(TICK_SECONDS / self.speed_multiplier)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            logger.exception("Simulation scenario '%s' crashed", self.scenario_key)
        finally:
            self.running = False


_engine: SimulationEngine | None = None


def get_simulation_engine() -> SimulationEngine:
    global _engine
    if _engine is None:
        _engine = SimulationEngine()
    return _engine
