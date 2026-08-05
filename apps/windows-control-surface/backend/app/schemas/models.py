"""Schemas for training runs and the model registry."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SplitStrategy(str, Enum):
    group_by_participant = "group_by_participant"
    group_by_session = "group_by_session"
    chronological_session = "chronological_session"
    leave_one_participant_out = "leave_one_participant_out"


class TargetName(str, Enum):
    overload_binary = "overload_binary"
    fatigue_binary = "fatigue_binary"
    focus_decline_binary = "focus_decline_binary"


class AlgorithmName(str, Enum):
    logistic_regression = "logistic_regression"
    random_forest = "random_forest"
    xgboost = "xgboost"


class TrainingRunStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class TrainingRunRequest(BaseModel):
    dataset_path: str
    adapter: str = Field(description="One of: generic_canonical_csv, swell_kw, demo_synthetic")
    adapter_config_path: str | None = None
    targets: list[TargetName] = Field(default_factory=lambda: list(TargetName))
    algorithms: list[AlgorithmName] = Field(default_factory=lambda: list(AlgorithmName))
    split_strategy: SplitStrategy = SplitStrategy.group_by_participant
    feature_groups_include: list[str] | None = None
    hyperparameter_overrides: dict[str, dict[str, Any]] = Field(default_factory=dict)


class TrainingRunSummary(BaseModel):
    run_id: str
    status: TrainingRunStatus
    created_at: datetime
    updated_at: datetime
    dataset_fingerprint: str | None = None
    error_message: str | None = None
    log_lines: list[str] = Field(default_factory=list)
    produced_model_ids: list[str] = Field(default_factory=list)


class EvaluationMetrics(BaseModel):
    precision: float | None = None
    recall: float | None = None
    f1: float | None = None
    roc_auc: float | None = None
    pr_auc: float | None = None
    balanced_accuracy: float | None = None
    brier_score: float | None = None
    false_positive_rate: float | None = None
    false_negative_rate: float | None = None
    confusion_matrix: list[list[int]] | None = None
    calibration_curve: dict[str, list[float]] | None = None
    unavailable_metrics: list[str] = Field(default_factory=list)
    product_metrics: dict[str, float | None] = Field(default_factory=dict)
    product_metrics_unavailable: list[str] = Field(default_factory=list)


class ModelMetadata(BaseModel):
    model_id: str
    run_id: str
    target: TargetName
    algorithm: AlgorithmName
    training_timestamp: datetime
    schema_version: str
    dataset_fingerprint: str
    dataset_adapter: str
    feature_list: list[str]
    hyperparameters: dict[str, Any]
    evaluation_metrics: EvaluationMetrics
    artifact_path: str
    calibration_method: str | None = None
    git_commit_hash: str | None = None
    active: bool = False


class FeatureImportance(BaseModel):
    model_id: str
    global_importance: dict[str, float]
    method: str


class PredictionExplanation(BaseModel):
    model_id: str
    contributing_features: list[dict[str, float | str]]
    method: str
