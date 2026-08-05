from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.schemas.interventions import (
    InterventionCreate,
    InterventionFeedback,
    InterventionRecordOut,
)
from app.services import intervention_service
from app.services.live_state import get_live_state_service
from app.storage.db import get_session

router = APIRouter(prefix="/api/v1/interventions", tags=["interventions"])


@router.get("", response_model=list[InterventionRecordOut])
def list_interventions(session: Session = Depends(get_session)) -> list[InterventionRecordOut]:
    return intervention_service.list_interventions(session)


@router.post("", response_model=InterventionRecordOut)
def create_intervention(data: InterventionCreate, session: Session = Depends(get_session)) -> InterventionRecordOut:
    return intervention_service.create_intervention(session, data)


@router.post("/{intervention_id}/feedback", response_model=InterventionRecordOut)
def record_feedback(
    intervention_id: str, feedback: InterventionFeedback, session: Session = Depends(get_session)
) -> InterventionRecordOut:
    result = intervention_service.record_feedback(session, intervention_id, feedback)
    if result is None:
        raise HTTPException(404, f"Intervention '{intervention_id}' not found.")
    if feedback.accepted is not None or feedback.dismissed is not None:
        get_live_state_service().clear_current_intervention(intervention_id)
    return result
