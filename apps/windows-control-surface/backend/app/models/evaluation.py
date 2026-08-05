"""Evaluation metrics — statistical and product-level.

Product-level metrics that cannot be computed from a static offline
training/test split (they require live temporal event sequences and
intervention feedback) are explicitly listed in
EvaluationMetrics.product_metrics_unavailable rather than fabricated.
"""

from __future__ import annotations

import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import average_precision_score as pr_auc_score
from sklearn.metrics import (
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from app.schemas.models import EvaluationMetrics


def evaluate_binary_classifier(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    threshold: float = 0.5,
    window_stride_seconds: int = 30,
) -> EvaluationMetrics:
    y_pred = (y_prob >= threshold).astype(int)
    unavailable: list[str] = []

    n_classes = len(np.unique(y_true))
    roc_auc = pr_auc = None
    if n_classes < 2:
        unavailable += ["roc_auc", "pr_auc", "calibration_curve"]
    else:
        roc_auc = float(roc_auc_score(y_true, y_prob))
        pr_auc = float(pr_auc_score(y_true, y_prob))

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else None
    fnr = float(fn / (fn + tp)) if (fn + tp) > 0 else None

    calib = None
    if n_classes >= 2:
        try:
            frac_pos, mean_pred = calibration_curve(y_true, y_prob, n_bins=10, strategy="quantile")
            calib = {"mean_predicted": mean_pred.tolist(), "fraction_positive": frac_pos.tolist()}
        except ValueError:
            unavailable.append("calibration_curve")

    total_hours = max(len(y_true) * window_stride_seconds / 3600.0, 1e-9)
    product_metrics: dict[str, float | None] = {
        "overload_events_detected": float(tp),
        "missed_overload_events": float(fn),
        "false_interventions_per_hour": float(fp / total_hours),
    }
    product_unavailable = [
        "median_detection_delay",
        "intervention_acceptance_rate",
        "post_intervention_score_change",
    ]

    return EvaluationMetrics(
        precision=float(precision_score(y_true, y_pred, zero_division=0)),
        recall=float(recall_score(y_true, y_pred, zero_division=0)),
        f1=float(f1_score(y_true, y_pred, zero_division=0)),
        roc_auc=roc_auc,
        pr_auc=pr_auc,
        balanced_accuracy=float(balanced_accuracy_score(y_true, y_pred)),
        brier_score=float(brier_score_loss(y_true, y_prob)) if n_classes >= 2 else None,
        false_positive_rate=fpr,
        false_negative_rate=fnr,
        confusion_matrix=cm.tolist(),
        calibration_curve=calib,
        unavailable_metrics=unavailable,
        product_metrics=product_metrics,
        product_metrics_unavailable=product_unavailable,
    )
