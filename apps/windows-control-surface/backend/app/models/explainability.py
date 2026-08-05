"""Global feature importance, per-prediction contributions, and SHAP support.

Dashboard-facing explanation text must describe *signals*, never claim
causality about a medical/emotional state — see
app/services/explanation_language.py for the phrasing layer that consumes
this module's output.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

logger = logging.getLogger(__name__)


def _unwrap_base_estimator(fitted_model) -> Pipeline | None:
    if isinstance(fitted_model, CalibratedClassifierCV):
        if not fitted_model.calibrated_classifiers_:
            return None
        return fitted_model.calibrated_classifiers_[0].estimator
    return fitted_model


def global_feature_importance(fitted_model, feature_names: list[str], algorithm: str) -> dict[str, float]:
    base = _unwrap_base_estimator(fitted_model)
    if base is None:
        return {}
    estimator = base.named_steps["estimator"]

    if algorithm == "logistic_regression":
        coefs = np.asarray(estimator.coef_).ravel()
        return dict(zip(feature_names, [float(c) for c in coefs], strict=True))
    if hasattr(estimator, "feature_importances_"):
        return dict(
            zip(feature_names, [float(v) for v in estimator.feature_importances_], strict=True)
        )
    return {}


def try_shap_importance(fitted_model, X_sample: pd.DataFrame, feature_names: list[str]) -> dict[str, float] | None:
    """Best-effort SHAP global importance for tree models. Returns None (not
    an error) if shap is unavailable or the model type is unsupported —
    "where practical" per the spec, never fabricated."""
    base = _unwrap_base_estimator(fitted_model)
    if base is None:
        return None
    estimator = base.named_steps["estimator"]
    if not hasattr(estimator, "feature_importances_"):
        return None
    try:
        import shap

        transformed = base.named_steps["scaler"].transform(base.named_steps["imputer"].transform(X_sample))
        explainer = shap.TreeExplainer(estimator)
        shap_values = explainer.shap_values(transformed)
        if isinstance(shap_values, list):
            shap_values = shap_values[-1]
        mean_abs = np.abs(shap_values).mean(axis=0)
        return dict(zip(feature_names, [float(v) for v in mean_abs], strict=True))
    except Exception:  # noqa: BLE001 — SHAP is optional/best-effort.
        logger.exception("SHAP importance computation failed; falling back to model-native importance.")
        return None


def per_prediction_contributions(
    fitted_model, feature_names: list[str], algorithm: str, x_row: pd.DataFrame, top_k: int = 5
) -> list[dict[str, float | str]]:
    """Approximate per-prediction contribution: for logistic regression this
    is coefficient * standardized feature value; for tree models this falls
    back to global importance weighted by how far the row's value is from
    the training median (an approximation, not true SHAP, when SHAP is
    unavailable for this model instance)."""
    base = _unwrap_base_estimator(fitted_model)
    if base is None:
        return []
    estimator = base.named_steps["estimator"]
    imputed = base.named_steps["imputer"].transform(x_row)
    scaled = base.named_steps["scaler"].transform(imputed)[0]

    if algorithm == "logistic_regression" and isinstance(estimator, LogisticRegression):
        coefs = np.asarray(estimator.coef_).ravel()
        contributions = coefs * scaled
    else:
        importances = global_feature_importance(fitted_model, feature_names, algorithm)
        contributions = np.array([importances.get(f, 0.0) for f in feature_names]) * scaled

    order = np.argsort(-np.abs(contributions))[:top_k]
    return [
        {
            "feature": feature_names[i],
            "contribution": float(contributions[i]),
            "direction": "increases" if contributions[i] > 0 else "decreases",
        }
        for i in order
    ]
