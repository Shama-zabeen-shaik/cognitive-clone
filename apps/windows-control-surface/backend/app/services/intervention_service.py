from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.schemas.interventions import (
    InterventionCreate,
    InterventionFeedback,
    InterventionRecordOut,
)
from app.storage.orm import InterventionRecord


def _to_out(record: InterventionRecord) -> InterventionRecordOut:
    return InterventionRecordOut(
        intervention_id=record.intervention_id,
        timestamp=record.timestamp,
        estimated_state=json.loads(record.estimated_state_json),
        probable_contributors=json.loads(record.probable_contributors_json),
        category=record.category,
        trigger_reason=record.trigger_reason,
        accepted=record.accepted,
        dismissed=record.dismissed,
        pre_intervention_score=record.pre_intervention_score,
        post_intervention_score=record.post_intervention_score,
        recovery_duration_seconds=record.recovery_duration_seconds,
        helpful_feedback=record.helpful_feedback,
        source_mode=record.source_mode,
    )


def create_intervention(session: Session, data: InterventionCreate) -> InterventionRecordOut:
    record = InterventionRecord(
        intervention_id=f"iv-{uuid4().hex[:12]}",
        timestamp=datetime.now(UTC),
        estimated_state_json=json.dumps(data.estimated_state),
        probable_contributors_json=json.dumps(data.probable_contributors),
        category=data.category.value,
        trigger_reason=data.trigger_reason,
        pre_intervention_score=data.pre_intervention_score,
        source_mode=data.source_mode.value,
    )
    session.add(record)
    session.flush()
    return _to_out(record)


def record_feedback(
    session: Session, intervention_id: str, feedback: InterventionFeedback
) -> InterventionRecordOut | None:
    record = session.get(InterventionRecord, intervention_id)
    if record is None:
        return None
    now = datetime.now(UTC)
    if feedback.accepted is not None:
        record.accepted = feedback.accepted
    if feedback.dismissed is not None:
        record.dismissed = feedback.dismissed
    if feedback.post_intervention_score is not None:
        record.post_intervention_score = feedback.post_intervention_score
        record.recovery_duration_seconds = (now - record.timestamp).total_seconds()
    if feedback.helpful_feedback is not None:
        record.helpful_feedback = feedback.helpful_feedback
    record.feedback_timestamp = now
    session.flush()
    return _to_out(record)


def list_interventions(session: Session, limit: int = 200) -> list[InterventionRecordOut]:
    stmt = select(InterventionRecord).order_by(InterventionRecord.timestamp.desc()).limit(limit)
    return [_to_out(r) for r in session.scalars(stmt).all()]


def get_intervention(session: Session, intervention_id: str) -> InterventionRecordOut | None:
    record = session.get(InterventionRecord, intervention_id)
    return _to_out(record) if record else None
