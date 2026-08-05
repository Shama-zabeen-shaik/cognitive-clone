"""Deterministic intervention policy: persistence (no firing on one isolated
high reading), sustained-duration requirement, and a per-category cooldown
after dismissal — per configs/intervention_thresholds.yaml. No contextual
bandit (CLAUDE spec: not until sufficient outcome data exists)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any


@dataclass
class CategoryState:
    consecutive_high: int = 0
    high_since: datetime | None = None
    cooldown_until: datetime | None = None


@dataclass
class InterventionDecision:
    should_trigger: bool
    category: str | None
    trigger_reason: str | None


@dataclass
class InterventionRuleEngine:
    config: dict[str, Any]
    _category_state: dict[str, CategoryState] = field(default_factory=dict)

    def _state_for(self, category: str) -> CategoryState:
        return self._category_state.setdefault(category, CategoryState())

    def evaluate(self, scores: dict[str, float], features: dict[str, float], now: datetime) -> InterventionDecision:
        persistence = self.config["persistence"]
        min_consecutive = persistence["min_consecutive_high_predictions"]
        min_sustained = timedelta(seconds=persistence["min_sustained_seconds"])

        candidates: list[tuple[str, str]] = []

        for score_name, rule in self.config["thresholds"].items():
            value = scores.get(score_name)
            if value is None:
                continue
            triggered = (
                value > rule["trigger_above"] if "trigger_above" in rule else value < rule["trigger_below"]
            )
            category = rule["category"]
            state = self._state_for(category)
            if triggered:
                state.consecutive_high += 1
                if state.high_since is None:
                    state.high_since = now
            else:
                state.consecutive_high = 0
                state.high_since = None
                continue

            sustained_ok = state.consecutive_high >= min_consecutive and (now - state.high_since) >= min_sustained
            in_cooldown = state.cooldown_until is not None and now < state.cooldown_until
            if sustained_ok and not in_cooldown:
                sustained_for = (now - state.high_since).seconds
                candidates.append((category, f"{score_name}={value:.1f} sustained for {sustained_for}s"))

        posture_rule = self.config.get("posture_rule", {})
        too_close = features.get("too_close_ratio")
        category = posture_rule.get("category", "posture_adjustment")
        state = self._state_for(category)
        posture_triggered = (
            too_close is not None
            and too_close > posture_rule.get("too_close_ratio_trigger_above", 1.0)
        )
        if posture_triggered:
            state.consecutive_high += 1
            if state.high_since is None:
                state.high_since = now
            sustained_ok = (
                state.consecutive_high >= posture_rule.get("min_consecutive_windows", min_consecutive)
                and (now - state.high_since)
                >= timedelta(seconds=posture_rule.get("min_sustained_seconds", persistence["min_sustained_seconds"]))
            )
            in_cooldown = state.cooldown_until is not None and now < state.cooldown_until
            if sustained_ok and not in_cooldown:
                sustained_for = (now - state.high_since).seconds
                candidates.append((category, f"proximity trend sustained for {sustained_for}s"))
        else:
            state.consecutive_high = 0
            state.high_since = None

        meeting_rule = self.config.get("meeting_rule", {})
        if features.get("meeting_within_15_minutes") and meeting_rule.get(
            "suppress_other_categories_when_meeting_within_minutes", 0
        ) >= 15:
            candidates = [c for c in candidates if c[0] == meeting_rule.get("category")]

        if not candidates:
            return InterventionDecision(should_trigger=False, category=None, trigger_reason=None)

        category, reason = candidates[0]
        return InterventionDecision(should_trigger=True, category=category, trigger_reason=reason)

    def start_cooldown(self, category: str, now: datetime) -> None:
        state = self._state_for(category)
        cooldown = timedelta(seconds=self.config["persistence"]["cooldown_seconds"])
        state.cooldown_until = now + cooldown
        state.consecutive_high = 0
        state.high_since = None
