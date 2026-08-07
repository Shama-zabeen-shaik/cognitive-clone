from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    arduino,
    dashboard,
    datasets,
    devices,
    features,
    health,
    inference,
    interventions,
    models,
    rb3,
    signals,
    simulation,
    system,
    training,
    watch,
    ws,
)

api_router = APIRouter()
_modules = (
    health,
    arduino,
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
    rb3,
)
for module in _modules:
    api_router.include_router(module.router)
