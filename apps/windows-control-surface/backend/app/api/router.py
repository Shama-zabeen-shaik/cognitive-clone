from __future__ import annotations

from fastapi import APIRouter

from app.api import (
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
    ws,
)

api_router = APIRouter()
_modules = (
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
)
for module in _modules:
    api_router.include_router(module.router)
