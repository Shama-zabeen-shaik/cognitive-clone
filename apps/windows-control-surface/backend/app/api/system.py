from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.services.system_status import build_system_status
from app.storage.db import get_session

router = APIRouter(prefix="/api/v1/system", tags=["system"])


@router.get("/status")
def system_status(session: Session = Depends(get_session)) -> dict:
    return build_system_status(session)
