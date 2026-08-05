from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

from app.schemas.dashboard import CurrentState, StateHistory
from app.services.live_state import get_live_state_service

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/current-state", response_model=CurrentState)
def current_state() -> CurrentState:
    live = get_live_state_service()
    return live.recompute(datetime.now(UTC))


@router.get("/history", response_model=StateHistory)
def history(minutes: int = 15) -> StateHistory:
    return get_live_state_service().get_history(minutes=minutes)
