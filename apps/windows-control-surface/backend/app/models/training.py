"""Training pipeline: prepare features, split, fit + calibrate, evaluate.

Algorithms: LogisticRegression, RandomForestClassifier, XGBoostClassifier
(CLAUDE execution rule #11: never an LLM as the numerical state classifier).
Labels are always excluded from the input feature matrix (rule #12) — see
FeatureSchema.default_training_inputs(), which also excludes the
intervention_feedback group by default (see feature_schema.v1.yaml).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import yaml
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.core.paths import backend_config_dir
from app.data.validation import validate_split_participant_overlap
from app.features.splits import make_split
from app.models.evaluation import evaluate_binary_classifier
from app.schemas.feature_schema import FeatureSchema

logger = logging.getLogger(__name__)

ALGORITHM_FACTORIES = {
    "logistic_regression": lambda params: LogisticRegression(**params),
    "random_forest": lambda params: RandomForestClassifier(**params),
    "xgboost": lambda params: XGBClassifier(**params),
}


def load_training_config() -> dict[str, Any]:
    with open(backend_config_dir() / "training.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@dataclass
class PreparedData:
    X: pd.DataFrame
    y: pd.Series
    groups: pd.Series
    feature_names: list[str]


def prepare_xy(
    df: pd.DataFrame,
    schema: FeatureSchema,
    label_column: str,
    feature_groups_include: list[str] | None = None,
) -> PreparedData:
    if label_column not in df.columns:
        raise ValueError(f"Label column '{label_column}' not present in dataset.")

    labeled = df[df[label_column].notna()].copy()
    if labeled.empty:
        raise ValueError(f"No rows with a non-null '{label_column}' — cannot train.")

    if feature_groups_include:
        candidate_fields = [f for f in schema.inputs() if f.group in feature_groups_include]
    else:
        candidate_fields = schema.default_training_inputs()

    # All-null columns carry no information and older sklearn versions drop
    # them inside SimpleImputer, which can make the registered feature list
    # disagree with the estimator's actual input width. Exclude them before
    # fitting and preserve only genuinely observed modalities in provenance.
    feature_names = [
        f.name for f in candidate_fields
        if f.name in labeled.columns and labeled[f.name].notna().any()
    ]

    bool_map = {True: 1.0, False: 0.0, "True": 1.0, "False": 0.0, "true": 1.0, "false": 0.0}
    X = labeled[feature_names].copy()
    for col in X.columns:
        X[col] = pd.to_numeric(X[col].map(bool_map).where(X[col].isin(bool_map.keys()), X[col]), errors="coerce")

    y = labeled[label_column].astype(int)
    groups = labeled["participant_id"]
    return PreparedData(X=X, y=y, groups=groups, feature_names=feature_names)


def build_pipeline(algorithm: str, hyperparams: dict[str, Any]) -> Pipeline:
    factory = ALGORITHM_FACTORIES.get(algorithm)
    if factory is None:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    estimator = factory(hyperparams)
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("estimator", estimator),
        ]
    )


@dataclass
class TrainedModelResult:
    algorithm: str
    target: str
    pipeline: Any  # CalibratedClassifierCV
    feature_names: list[str]
    hyperparameters: dict[str, Any]
    metrics: Any
    calibration_method: str
    split_info: dict


def train_one(
    df: pd.DataFrame,
    schema: FeatureSchema,
    *,
    target_name: str,
    label_column: str,
    algorithm: str,
    split_strategy: str,
    training_config: dict[str, Any],
    feature_groups_include: list[str] | None = None,
    hyperparameter_overrides: dict[str, Any] | None = None,
) -> TrainedModelResult:
    prepared = prepare_xy(df, schema, label_column, feature_groups_include)
    labeled_df = df.loc[prepared.X.index]

    split = make_split(
        labeled_df,
        split_strategy,
        test_size=training_config["split"]["test_size"],
        seed=training_config["split"]["random_seed"],
    )
    overlap_issues = validate_split_participant_overlap(
        set(labeled_df.loc[split.train_index, "participant_id"]),
        set(labeled_df.loc[split.test_index, "participant_id"]),
    )
    if split.strategy.startswith("group_by") and overlap_issues:
        raise RuntimeError(f"Unexpected participant overlap for {split.strategy}: {overlap_issues[0].message}")

    X_train, X_test = prepared.X.loc[split.train_index], prepared.X.loc[split.test_index]
    y_train, y_test = prepared.y.loc[split.train_index], prepared.y.loc[split.test_index]

    algo_config = training_config["models"][algorithm]
    hyperparams = dict(algo_config.get("params", {}))
    hyperparams.pop("promotion_min_pr_auc_gain", None)
    if hyperparameter_overrides:
        hyperparams.update(hyperparameter_overrides)

    base_pipeline = build_pipeline(algorithm, hyperparams)

    cv_folds = training_config["calibration"]["cv_folds"]
    min_class_count = int(y_train.value_counts().min()) if y_train.nunique() > 1 else 1
    effective_cv = max(2, min(cv_folds, min_class_count))
    if y_train.nunique() < 2 or min_class_count < effective_cv:
        logger.warning(
            "Falling back to an uncalibrated fit for %s/%s — insufficient class balance to calibrate.",
            target_name,
            algorithm,
        )
        calibrated = base_pipeline.fit(X_train, y_train)
        calibration_method = "none (insufficient data to calibrate)"
    else:
        calibrated = CalibratedClassifierCV(
            base_pipeline, method=training_config["calibration"]["method"], cv=effective_cv
        )
        calibrated.fit(X_train, y_train)
        calibration_method = training_config["calibration"]["method"]

    if hasattr(calibrated, "predict_proba"):
        y_prob = calibrated.predict_proba(X_test)[:, 1] if y_test.nunique() > 0 else np.zeros(len(y_test))
    else:
        y_prob = calibrated.decision_function(X_test)

    metrics = evaluate_binary_classifier(
        y_test.to_numpy(), y_prob, window_stride_seconds=training_config["window"]["stride_seconds"]
    )

    return TrainedModelResult(
        algorithm=algorithm,
        target=target_name,
        pipeline=calibrated,
        feature_names=prepared.feature_names,
        hyperparameters=hyperparams,
        metrics=metrics,
        calibration_method=calibration_method,
        split_info={
            "strategy": split.strategy,
            "test_size": training_config["split"]["test_size"],
            "train_rows": len(X_train),
            "test_rows": len(X_test),
            **split.info,
        },
    )
