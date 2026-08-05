from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.events import SourceMode


class InterventionCategory(str, Enum):
    protect_focus = "protect_focus"
    posture_adjustment = "posture_adjustment"
    short_break = "short_break"
    reduce_interruptions = "reduce_interruptions"
    environmental_adjustment = "environmental_adjustment"
    user_check_in = "user_check_in"
    no_interruption = "no_interruption"


class InterventionCreate(BaseModel):
    estimated_state: dict[str, float]
    probable_contributors: list[str] = Field(default_factory=list)
    category: InterventionCategory
    trigger_reason: str
    pre_intervention_score: float
    source_mode: SourceMode = SourceMode.simulated


class InterventionFeedback(BaseModel):
    accepted: bool | None = None
    dismissed: bool | None = None
    post_intervention_score: float | None = None
    helpful_feedback: bool | None = None


class InterventionRecordOut(BaseModel):
    intervention_id: str
    timestamp: datetime
    estimated_state: dict[str, float]
    probable_contributors: list[str]
    category: InterventionCategory
    trigger_reason: str
    accepted: bool | None
    dismissed: bool | None
    pre_intervention_score: float
    post_intervention_score: float | None
    recovery_duration_seconds: float | None
    helpful_feedback: bool | None
    source_mode: SourceMode
