from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TrainingRunRecord(Base):
    __tablename__ = "training_runs"

    run_id: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str] = mapped_column(String, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    request_json: Mapped[str] = mapped_column(Text)
    dataset_fingerprint: Mapped[str | None] = mapped_column(String, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    log_lines_json: Mapped[str] = mapped_column(Text, default="[]")
    produced_model_ids_json: Mapped[str] = mapped_column(Text, default="[]")


class ModelRecord(Base):
    __tablename__ = "models"

    model_id: Mapped[str] = mapped_column(String, primary_key=True)
    run_id: Mapped[str] = mapped_column(String)
    target: Mapped[str] = mapped_column(String)
    algorithm: Mapped[str] = mapped_column(String)
    training_timestamp: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    schema_version: Mapped[str] = mapped_column(String)
    dataset_fingerprint: Mapped[str] = mapped_column(String)
    dataset_adapter: Mapped[str] = mapped_column(String)
    feature_list_json: Mapped[str] = mapped_column(Text)
    hyperparameters_json: Mapped[str] = mapped_column(Text)
    evaluation_metrics_json: Mapped[str] = mapped_column(Text)
    artifact_path: Mapped[str] = mapped_column(String)
    calibration_method: Mapped[str | None] = mapped_column(String, nullable=True)
    git_commit_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=False)


class InterventionRecord(Base):
    __tablename__ = "interventions"

    intervention_id: Mapped[str] = mapped_column(String, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    estimated_state_json: Mapped[str] = mapped_column(Text)
    probable_contributors_json: Mapped[str] = mapped_column(Text, default="[]")
    category: Mapped[str] = mapped_column(String)
    trigger_reason: Mapped[str] = mapped_column(Text)
    accepted: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    dismissed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pre_intervention_score: Mapped[float] = mapped_column(Float)
    post_intervention_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    recovery_duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    helpful_feedback: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    source_mode: Mapped[str] = mapped_column(String)
    feedback_timestamp: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SignalEventRecord(Base):
    __tablename__ = "signal_events"

    event_id: Mapped[str] = mapped_column(String, primary_key=True)
    device_id: Mapped[str] = mapped_column(String)
    device_type: Mapped[str] = mapped_column(String)
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    signal_type: Mapped[str] = mapped_column(String)
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)
    quality: Mapped[float] = mapped_column(Float, default=1.0)
    source_mode: Mapped[str] = mapped_column(String)
    metadata_json: Mapped[str] = mapped_column(JSON, default=dict)
