"""Local model registry — SQLite metadata (app/storage/orm.py) + serialized
artifacts under models/scoring-engine/artifacts/ (gitignored)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

import joblib
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.paths import artifacts_dir
from app.schemas.models import EvaluationMetrics, ModelMetadata
from app.storage.orm import ModelRecord, TrainingRunRecord


def save_artifact(model_id: str, fitted_pipeline) -> str:
    path = artifacts_dir() / f"{model_id}.joblib"
    joblib.dump(fitted_pipeline, path)
    return str(path)


def load_artifact(artifact_path: str):
    return joblib.load(artifact_path)


def _record_to_metadata(record: ModelRecord) -> ModelMetadata:
    return ModelMetadata(
        model_id=record.model_id,
        run_id=record.run_id,
        target=record.target,
        algorithm=record.algorithm,
        training_timestamp=record.training_timestamp,
        schema_version=record.schema_version,
        dataset_fingerprint=record.dataset_fingerprint,
        dataset_adapter=record.dataset_adapter,
        feature_list=json.loads(record.feature_list_json),
        hyperparameters=json.loads(record.hyperparameters_json),
        evaluation_metrics=EvaluationMetrics(**json.loads(record.evaluation_metrics_json)),
        artifact_path=record.artifact_path,
        calibration_method=record.calibration_method,
        git_commit_hash=record.git_commit_hash,
        active=record.active,
    )


def register_model(
    session: Session,
    *,
    run_id: str,
    target: str,
    algorithm: str,
    schema_version: str,
    dataset_fingerprint: str,
    dataset_adapter: str,
    feature_list: list[str],
    hyperparameters: dict,
    evaluation_metrics: EvaluationMetrics,
    artifact_path: str,
    calibration_method: str | None,
    git_commit_hash: str | None,
) -> ModelMetadata:
    model_id = f"m-{uuid4().hex[:12]}"
    record = ModelRecord(
        model_id=model_id,
        run_id=run_id,
        target=target,
        algorithm=algorithm,
        training_timestamp=datetime.now(UTC),
        schema_version=schema_version,
        dataset_fingerprint=dataset_fingerprint,
        dataset_adapter=dataset_adapter,
        feature_list_json=json.dumps(feature_list),
        hyperparameters_json=json.dumps(hyperparameters),
        evaluation_metrics_json=evaluation_metrics.model_dump_json(),
        artifact_path=artifact_path,
        calibration_method=calibration_method,
        git_commit_hash=git_commit_hash,
        active=False,
    )
    session.add(record)
    session.flush()
    return _record_to_metadata(record)


def list_models(session: Session, target: str | None = None) -> list[ModelMetadata]:
    stmt = select(ModelRecord)
    if target:
        stmt = stmt.where(ModelRecord.target == target)
    stmt = stmt.order_by(ModelRecord.training_timestamp.desc())
    return [_record_to_metadata(r) for r in session.scalars(stmt).all()]


def get_model(session: Session, model_id: str) -> ModelMetadata | None:
    record = session.get(ModelRecord, model_id)
    return _record_to_metadata(record) if record else None


def get_model_record(session: Session, model_id: str) -> ModelRecord | None:
    return session.get(ModelRecord, model_id)


def get_active_model(session: Session, target: str) -> ModelMetadata | None:
    stmt = select(ModelRecord).where(ModelRecord.target == target, ModelRecord.active == True)  # noqa: E712
    record = session.scalars(stmt).first()
    return _record_to_metadata(record) if record else None


class ActivationError(Exception):
    pass


def activate_model(session: Session, model_id: str) -> ModelMetadata:
    from pathlib import Path

    record = session.get(ModelRecord, model_id)
    if record is None:
        raise ActivationError(f"Model '{model_id}' not found in registry.")
    if not Path(record.artifact_path).exists():
        raise ActivationError(
            f"Model '{model_id}' artifact missing at {record.artifact_path} — cannot activate."
        )

    from app.schemas.feature_schema import load_feature_schema

    current_schema = load_feature_schema()
    if record.schema_version != current_schema.version:
        raise ActivationError(
            f"Model '{model_id}' was trained against schema {record.schema_version}, "
            f"but the running schema is {current_schema.version} — cannot activate."
        )

    stmt = select(ModelRecord).where(ModelRecord.target == record.target, ModelRecord.active == True)  # noqa: E712
    for other in session.scalars(stmt).all():
        other.active = False
    record.active = True
    session.flush()
    return _record_to_metadata(record)


def create_training_run(session: Session, request_json: str) -> str:
    run_id = f"run-{uuid4().hex[:12]}"
    record = TrainingRunRecord(
        run_id=run_id,
        status="pending",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
        request_json=request_json,
        log_lines_json="[]",
        produced_model_ids_json="[]",
    )
    session.add(record)
    session.flush()
    return run_id


def append_run_log(session: Session, run_id: str, line: str) -> None:
    record = session.get(TrainingRunRecord, run_id)
    if record is None:
        return
    lines = json.loads(record.log_lines_json)
    lines.append(line)
    record.log_lines_json = json.dumps(lines)
    record.updated_at = datetime.now(UTC)


def set_run_status(
    session: Session,
    run_id: str,
    status: str,
    *,
    error_message: str | None = None,
    dataset_fingerprint: str | None = None,
    produced_model_ids: list[str] | None = None,
) -> None:
    record = session.get(TrainingRunRecord, run_id)
    if record is None:
        return
    record.status = status
    record.updated_at = datetime.now(UTC)
    if error_message is not None:
        record.error_message = error_message
    if dataset_fingerprint is not None:
        record.dataset_fingerprint = dataset_fingerprint
    if produced_model_ids is not None:
        record.produced_model_ids_json = json.dumps(produced_model_ids)


def get_training_run(session: Session, run_id: str) -> TrainingRunRecord | None:
    return session.get(TrainingRunRecord, run_id)


def list_training_runs(session: Session) -> list[TrainingRunRecord]:
    stmt = select(TrainingRunRecord).order_by(TrainingRunRecord.created_at.desc())
    return list(session.scalars(stmt).all())


def training_run_to_summary(record: TrainingRunRecord):
    from app.schemas.models import TrainingRunSummary

    return TrainingRunSummary(
        run_id=record.run_id,
        status=record.status,
        created_at=record.created_at,
        updated_at=record.updated_at,
        dataset_fingerprint=record.dataset_fingerprint,
        error_message=record.error_message,
        log_lines=json.loads(record.log_lines_json),
        produced_model_ids=json.loads(record.produced_model_ids_json),
    )
