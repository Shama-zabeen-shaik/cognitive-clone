from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

from app.schemas.dashboard import (
    CurrentState,
    StateHistory,
    SupportActionRequest,
    SupportActionResponse,
    WorkweekOverview,
)
from app.services.live_state import get_live_state_service
from app.services.support_orchestrator import orchestrate_support
from app.services.workweek import build_workweek

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/current-state", response_model=CurrentState)
def current_state() -> CurrentState:
    live = get_live_state_service()
    return live.recompute(datetime.now(UTC))


@router.get("/history", response_model=StateHistory)
def history(minutes: int = 15) -> StateHistory:
    return get_live_state_service().get_history(minutes=minutes)


@router.get("/workweek", response_model=WorkweekOverview)
def workweek() -> WorkweekOverview:
    live = get_live_state_service()
    current = live.recompute(datetime.now(UTC))
    return build_workweek(current, live.latest_model_features)


@router.post("/support", response_model=SupportActionResponse)
async def support(request: SupportActionRequest) -> SupportActionResponse:
    """Start or clear a user-consented, local multi-device support moment."""
    return await orchestrate_support(request)
