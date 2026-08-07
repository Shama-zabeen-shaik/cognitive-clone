from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.schemas.events import SignalBatch
from app.services.live_state import get_live_state_service
from app.storage.db import get_session
from app.storage.orm import SignalEventRecord

router = APIRouter(prefix="/api/v1/signals", tags=["signals"])


@router.get("/model-inputs")
def current_model_inputs() -> dict:
    """Return the canonical feature snapshot currently entering scoring."""
    live = get_live_state_service()
    return {"features": live.latest_model_features}


@router.post("/batch")
async def ingest_signal_batch(batch: SignalBatch) -> dict:
    live = get_live_state_service()
    accepted_ids = await live.ingest_events(batch.events)
    return {"accepted": len(accepted_ids)}


@router.get("/history")
def signal_history(
    minutes: int = 60,
    device_id: str | None = None,
    signal_type: str | None = None,
    session: Session = Depends(get_session),
) -> list[dict]:
    cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
    stmt = select(SignalEventRecord).where(SignalEventRecord.timestamp >= cutoff)
    if device_id:
        stmt = stmt.where(SignalEventRecord.device_id == device_id)
    if signal_type:
        stmt = stmt.where(SignalEventRecord.signal_type == signal_type)
    stmt = stmt.order_by(SignalEventRecord.timestamp.asc()).limit(5000)
    rows = session.scalars(stmt).all()
    return [
        {
            "timestamp": r.timestamp,
            "device_id": r.device_id,
            "device_type": r.device_type,
            "signal_type": r.signal_type,
            "value": r.value,
            "source_mode": r.source_mode,
        }
        for r in rows
    ]


@router.get("/available-types")
def available_signal_types(session: Session = Depends(get_session)) -> dict:
    stmt = select(SignalEventRecord.signal_type, SignalEventRecord.device_id).distinct()
    rows = session.execute(stmt).all()
    return {
        "signal_types": sorted({r[0] for r in rows}),
        "device_ids": sorted({r[1] for r in rows}),
    }
