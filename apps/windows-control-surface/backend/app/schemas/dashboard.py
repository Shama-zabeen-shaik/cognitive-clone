from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.events import SourceMode


class ContributingFactor(BaseModel):
    feature: str
    display_label: str
    direction: str  # "increases" | "decreases"


class ConfidenceBreakdown(BaseModel):
    modality_coverage: float = Field(default=0.0, ge=0, le=1)
    signal_quality: float = Field(default=0.0, ge=0, le=1)
    cross_modal_support: float = Field(default=0.0, ge=0, le=1)
    baseline_maturity: float = Field(default=0.0, ge=0, le=1)
    model_support: float = Field(default=0.0, ge=0, le=1)
    fresh_modalities: int = Field(default=0, ge=0)
    expected_modalities: int = Field(default=4, ge=1)


class LiveEvidence(BaseModel):
    device_type: str
    category: str
    label: str
    display_value: str
    statement: str
    tone: Literal["supportive", "neutral", "attention"] = "neutral"
    freshness_seconds: float | None = Field(default=None, ge=0)


class DeviceMetric(BaseModel):
    label: str
    value: str
    tone: Literal["supportive", "neutral", "attention"] = "neutral"


class DeviceContribution(BaseModel):
    device_type: str
    device_name: str
    role: str
    connected: bool
    status: Literal["live", "stale", "offline", "local"]
    freshness_seconds: float | None = Field(default=None, ge=0)
    metrics: list[DeviceMetric] = Field(default_factory=list)


class ContextEvent(BaseModel):
    event_id: str
    occurred_at: datetime
    title: str
    summary: str
    category: str
    device_type: str = "rb3_vision"
    load_at_event: float = Field(default=0.0, ge=0, le=100)
    confidence: float = Field(default=0.0, ge=0, le=1)
    metrics: list[DeviceMetric] = Field(default_factory=list)


class SupportRecommendation(BaseModel):
    mode: str = "observe"
    title: str = "No interruption needed"
    message: str = "The current pattern does not need support."
    available: bool = False
    requires_consent: bool = True


class EdgeProof(BaseModel):
    processing_mode: str = "On-device and local network"
    cloud_calls: int = Field(default=0, ge=0)
    inference_latency_ms: float | None = Field(default=None, ge=0)
    privacy_summary: str = "Derived signals only; raw camera frames are discarded on RB3."


class SupportActionRequest(BaseModel):
    mode: Literal["guided_breathing", "calm", "clear"] = "guided_breathing"
    duration_seconds: int = Field(default=60, ge=15, le=300)
    audio_allowed: bool = False


class SupportTargetResult(BaseModel):
    target: str
    status: Literal["dispatched", "unavailable", "failed"]
    detail: str
    command_id: str | None = None


class SupportActionResponse(BaseModel):
    mode: str
    started_at: datetime
    results: list[SupportTargetResult]
    local_only: bool = True


class CurrentState(BaseModel):
    cognitive_load: float = Field(ge=0, le=100)
    fatigue_risk: float = Field(ge=0, le=100)
    focus_stability: float = Field(ge=0, le=100)
    intervention_urgency: float = Field(ge=0, le=100)
    state_label: str
    confidence: float = Field(ge=0, le=1)
    confidence_breakdown: ConfidenceBreakdown = Field(default_factory=ConfidenceBreakdown)
    orchestration_phase: Literal[
        "observing",
        "context_assembling",
        "pattern_confirmed",
        "support_ready",
        "support_active",
        "recovery_observed",
    ] = "observing"
    source_mode: SourceMode
    active_devices: list[str]
    signal_freshness_seconds: dict[str, float]
    top_contributing_factors: list[ContributingFactor]
    live_evidence: list[LiveEvidence] = Field(default_factory=list)
    device_contributions: list[DeviceContribution] = Field(default_factory=list)
    context_events: list[ContextEvent] = Field(default_factory=list)
    support_recommendation: SupportRecommendation = Field(default_factory=SupportRecommendation)
    edge_proof: EdgeProof = Field(default_factory=EdgeProof)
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


class WorkweekDay(BaseModel):
    date: str
    day_label: str
    provenance: Literal["live", "research", "pending"]
    status_label: str
    source_label: str
    primary_label: str
    primary_score: float | None = Field(default=None, ge=0, le=100)
    posture_score: float | None = Field(default=None, ge=0, le=100)
    heart_rate_mean: float | None = Field(default=None, ge=0)


class WorkweekSource(BaseModel):
    title: str
    doi: str
    version: str
    license: str
    dataset_fingerprint: str
    disclaimer: str


class WorkweekOverview(BaseModel):
    week_start: str
    week_end: str
    days: list[WorkweekDay]
    research_source: WorkweekSource | None = None
    disclaimer: str
