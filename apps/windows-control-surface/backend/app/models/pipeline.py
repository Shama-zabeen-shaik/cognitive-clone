"""End-to-end training job orchestration: dataset load -> validate -> train
each (target, algorithm) -> register -> auto-activate the best model per
target. Runs synchronously; the caller (API background task or CLI) decides
whether to run it inline or in a thread. No fake progress bar — status and
log lines are written to the TrainingRunRecord as real work happens.
"""

from __future__ import annotations

import logging

from app.core.git import current_commit_hash
from app.core.hashing import dataset_fingerprint
from app.data.adapters import ADAPTER_REGISTRY
from app.data.adapters.base import DatasetAdapterError
from app.data.validation import validate_dataset
from app.models import registry
from app.models.training import load_training_config, train_one
from app.schemas.feature_schema import load_feature_schema
from app.schemas.models import TrainingRunRequest
from app.storage.db import session_scope

logger = logging.getLogger(__name__)


def run_training_job(run_id: str, request: TrainingRunRequest) -> None:
    with session_scope() as session:
        registry.set_run_status(session, run_id, "running")
        registry.append_run_log(session, run_id, f"Loading dataset via adapter '{request.adapter}'.")

    try:
        schema = load_feature_schema()
        adapter_cls = ADAPTER_REGISTRY.get(request.adapter)
        if adapter_cls is None:
            raise DatasetAdapterError(
                f"Unknown adapter '{request.adapter}'. Available: {list(ADAPTER_REGISTRY)}"
            )
        adapter = adapter_cls(schema)
        load_kwargs = {}
        if request.adapter_config_path and request.adapter == "swell_kw":
            load_kwargs["mapping_config_path"] = request.adapter_config_path
        result = adapter.load(request.dataset_path, **load_kwargs)
        df = result.dataframe

        with session_scope() as session:
            registry.append_run_log(
                session,
                run_id,
                f"Loaded {result.mapping_report.row_count} rows. "
                f"Unavailable fields: {result.mapping_report.unavailable_fields}.",
            )

        validation_report = validate_dataset(df, schema)
        if not validation_report.passed:
            error_lines = [i.message for i in validation_report.issues if i.severity == "error"]
            raise ValueError("Dataset validation failed: " + "; ".join(error_lines))

        fingerprint = dataset_fingerprint(df, request.adapter)
        commit_hash = current_commit_hash()
        training_config = load_training_config()

        with session_scope() as session:
            registry.append_run_log(session, run_id, f"Validation passed. Dataset fingerprint: {fingerprint}.")
            registry.set_run_status(session, run_id, "running", dataset_fingerprint=fingerprint)

        produced_model_ids: list[str] = []
        for target in request.targets:
            label_column = next(
                t["label_column"] for t in training_config["targets"] if t["name"] == target.value
            )
            target_results = []
            for algorithm in request.algorithms:
                with session_scope() as session:
                    registry.append_run_log(session, run_id, f"Training {algorithm.value} for {target.value}...")
                trained = train_one(
                    df,
                    schema,
                    target_name=target.value,
                    label_column=label_column,
                    algorithm=algorithm.value,
                    split_strategy=request.split_strategy.value,
                    training_config=training_config,
                    feature_groups_include=request.feature_groups_include,
                    hyperparameter_overrides=request.hyperparameter_overrides.get(algorithm.value),
                )
                target_results.append(trained)

                artifact_path = registry.save_artifact(f"{run_id}-{target.value}-{algorithm.value}", trained.pipeline)
                with session_scope() as session:
                    meta = registry.register_model(
                        session,
                        run_id=run_id,
                        target=target.value,
                        algorithm=algorithm.value,
                        schema_version=schema.version,
                        dataset_fingerprint=fingerprint,
                        dataset_adapter=request.adapter,
                        feature_list=trained.feature_names,
                        hyperparameters={**trained.hyperparameters, "split_info": trained.split_info},
                        evaluation_metrics=trained.metrics,
                        artifact_path=artifact_path,
                        calibration_method=trained.calibration_method,
                        git_commit_hash=commit_hash,
                    )
                    produced_model_ids.append(meta.model_id)
                    registry.append_run_log(
                        session,
                        run_id,
                        f"Registered {meta.model_id} ({algorithm.value}/{target.value}) "
                        f"pr_auc={trained.metrics.pr_auc}.",
                    )

            _auto_activate_best(session_scope, target.value, target_results, training_config, run_id)

        with session_scope() as session:
            registry.set_run_status(session, run_id, "completed", produced_model_ids=produced_model_ids)
            registry.append_run_log(session, run_id, "Training run completed.")

    except Exception as exc:  # noqa: BLE001 — surfaced as a real failure reason, not swallowed.
        logger.exception("Training run %s failed", run_id)
        with session_scope() as session:
            registry.set_run_status(session, run_id, "failed", error_message=str(exc))
            registry.append_run_log(session, run_id, f"FAILED: {exc}")


def _auto_activate_best(session_scope_fn, target: str, target_results, training_config, run_id) -> None:
    if not target_results:
        return
    by_algo = {r.algorithm: r for r in target_results}
    best = None
    for algo in ("logistic_regression", "random_forest"):
        r = by_algo.get(algo)
        if r is None or r.metrics.pr_auc is None:
            continue
        if best is None or r.metrics.pr_auc > best.metrics.pr_auc:
            best = r
    xgb = by_algo.get("xgboost")
    if xgb is not None and xgb.metrics.pr_auc is not None:
        min_gain = training_config["models"]["xgboost"].get("promotion_min_pr_auc_gain", 0.0)
        if best is None or (xgb.metrics.pr_auc - best.metrics.pr_auc) >= min_gain:
            best = xgb
    if best is None:
        best = target_results[0]

    with session_scope_fn() as session:
        from sqlalchemy import select

        from app.storage.orm import ModelRecord

        stmt = select(ModelRecord).where(
            ModelRecord.run_id == run_id, ModelRecord.target == target, ModelRecord.algorithm == best.algorithm
        )
        record = session.scalars(stmt).first()
        if record is not None:
            try:
                registry.activate_model(session, record.model_id)
                registry.append_run_log(
                    session, run_id, f"Auto-activated {record.model_id} ({best.algorithm}) for {target}."
                )
            except registry.ActivationError as e:
                registry.append_run_log(session, run_id, f"Could not auto-activate best model for {target}: {e}")
