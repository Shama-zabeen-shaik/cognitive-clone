from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.events import SourceMode


class ContributingFactor(BaseModel):
    feature: str
    display_label: str
    direction: str  # "increases" | "decreases"


class CurrentState(BaseModel):
    cognitive_load: float = Field(ge=0, le=100)
    fatigue_risk: float = Field(ge=0, le=100)
    focus_stability: float = Field(ge=0, le=100)
    intervention_urgency: float = Field(ge=0, le=100)
    state_label: str
    confidence: float = Field(ge=0, le=1)
    source_mode: SourceMode
    active_devices: list[str]
    signal_freshness_seconds: dict[str, float]
    top_contributing_factors: list[ContributingFactor]
    current_intervention_id: str | None
    recovery_status: str | None
    generated_at: datetime
    disclaimer: str = (
        "This is a probabilistic wellness/productivity signal, not a medical "
        "diagnosis. See docs/privacy-and-limitations.md."
    )


class StateHistoryPoint(BaseModel):
    timestamp: datetime
    cognitive_load: float
    fatigue_risk: float
    focus_stability: float
    intervention_urgency: float
    source_mode: SourceMode


class StateHistory(BaseModel):
    points: list[StateHistoryPoint]
