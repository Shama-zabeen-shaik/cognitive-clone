from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.simulation.engine import get_simulation_engine, load_scenario_config

router = APIRouter(prefix="/api/v1/simulation", tags=["simulation"])


class StartSimulationRequest(BaseModel):
    scenario: str
    seed: int | None = None
    speed_multiplier: float = 20.0


@router.get("/scenarios")
def list_scenarios() -> dict:
    return load_scenario_config()


@router.get("/status")
def simulation_status() -> dict:
    return get_simulation_engine().status()


@router.post("/start")
async def start_simulation(request: StartSimulationRequest) -> dict:
    engine = get_simulation_engine()
    try:
        await engine.start(request.scenario, seed=request.seed, speed_multiplier=request.speed_multiplier)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return engine.status()


@router.post("/stop")
async def stop_simulation() -> dict:
    engine = get_simulation_engine()
    await engine.stop()
    return engine.status()
