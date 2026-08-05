"""Fuse calibrated per-target probabilities into 0-100 dashboard scores,
per the documented weights in configs/training.yaml `dashboard_score_fusion`
(see docs/ml-workflow.md, "From probabilities to dashboard scores")."""

from __future__ import annotations

from typing import Any


def fuse_dashboard_scores(
    target_probabilities: dict[str, float], fusion_config: dict[str, Any]
) -> dict[str, float]:
    scores: dict[str, float] = {}
    for score_name, cfg in fusion_config.items():
        sources: dict[str, float] = cfg["sources"]
        weighted_sum = 0.0
        weight_total = 0.0
        for target, weight in sources.items():
            p = target_probabilities.get(target)
            if p is None:
                continue
            weighted_sum += p * weight
            weight_total += abs(weight)
        if weight_total == 0:
            scores[score_name] = 0.0
            continue
        raw = weighted_sum / weight_total
        if cfg.get("invert"):
            raw = 1 - abs(raw)
        scores[score_name] = float(max(0.0, min(100.0, (raw + 1) / 2 * 100 if raw < 0 else raw * 100)))
    return scores
