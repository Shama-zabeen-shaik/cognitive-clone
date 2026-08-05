"""Training runs as a real background task — status/log lines/failure
reason are all real (CLAUDE spec: "Do not build a fake progress bar")."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models import registry
from app.models.pipeline import run_training_job
from app.schemas.models import TrainingRunRequest, TrainingRunSummary
from app.storage.db import get_session, session_scope

router = APIRouter(prefix="/api/v1/training", tags=["training"])


@router.post("/run", response_model=TrainingRunSummary)
def start_training_run(
    request: TrainingRunRequest, background_tasks: BackgroundTasks, session: Session = Depends(get_session)
) -> TrainingRunSummary:
    run_id = registry.create_training_run(session, request.model_dump_json())
    session.commit()
    background_tasks.add_task(run_training_job, run_id, request)
    with session_scope() as s2:
        record = registry.get_training_run(s2, run_id)
        return registry.training_run_to_summary(record)


@router.get("/runs", response_model=list[TrainingRunSummary])
def list_training_runs(session: Session = Depends(get_session)) -> list[TrainingRunSummary]:
    return [registry.training_run_to_summary(r) for r in registry.list_training_runs(session)]


@router.get("/runs/{run_id}", response_model=TrainingRunSummary)
def get_training_run(run_id: str, session: Session = Depends(get_session)) -> TrainingRunSummary:
    record = registry.get_training_run(session, run_id)
    if record is None:
        raise HTTPException(404, f"Training run '{run_id}' not found.")
    return registry.training_run_to_summary(record)
