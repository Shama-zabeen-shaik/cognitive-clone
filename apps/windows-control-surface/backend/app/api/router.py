from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    cognitive_buddy,
    dashboard,
    datasets,
    devices,
    features,
    health,
    inference,
    interventions,
    models,
    signals,
    simulation,
    system,
    training,
    watch,
    ws,
)

api_router = APIRouter()
_modules = (
    cognitive_buddy,
    health,
    features,
    datasets,
    training,
    models,
    inference,
    signals,
    interventions,
    dashboard,
    system,
    simulation,
    ws,
    devices,
    watch,
)
for module in _modules:
    api_router.include_router(module.router)
