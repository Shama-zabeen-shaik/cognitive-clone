"""Orchestrates the real-time loop: ingest LiveSignalEvents -> window/
aggregate -> run active models -> fuse to dashboard scores -> EMA smooth ->
evaluate intervention rules -> persist/broadcast. This is the "sense -> fuse
-> estimate -> explain -> intervene" half of the closed loop described in
the project brief; "verify -> personalize" is the Intervention Outcomes
feedback loop (app/services/intervention_service.py)."""

from __future__ import annotations

import json
import logging
import math
from collections import deque
from datetime import UTC, datetime, timedelta

import pandas as pd
import yaml

from app.core.paths import backend_config_dir
from app.features.signal_normalization import normalize_for_model
from app.features.windowing import SignalWindowBuffer, WindowConfig
from app.inference.accelerated_backend import MultiTargetOnnxBackend
from app.inference.backend import InferenceBackend
from app.inference.fusion import fuse_dashboard_scores
from app.inference.intervention_rules import InterventionRuleEngine
from app.inference.smoothing import EmaSmoother
from app.models import explainability, registry
from app.models.registry import load_artifact
from app.schemas.dashboard import CurrentState, StateHistory, StateHistoryPoint
from app.schemas.events import DeviceState, LiveSignalEvent, SourceMode
from app.schemas.interventions import InterventionCategory, InterventionCreate, InterventionFeedback
from app.schemas.models import TargetName
from app.services import intervention_service
from app.services.explanation_language import build_contributing_factors
from app.services.websocket_hub import hub
from app.storage.db import session_scope
from app.storage.orm import SignalEventRecord

logger = logging.getLogger(__name__)

DEVICE_STALE_SECONDS = 90
HISTORY_MAXLEN = 2000


def _load_yaml(path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class LiveStateService:
    def __init__(
        self,
        inference_backend: InferenceBackend,
        accelerated_backend: MultiTargetOnnxBackend | None = None,
    ) -> None:
        self.inference_backend = inference_backend
        self.accelerated_backend = accelerated_backend
        self.selected_inference_provider = inference_backend.name
        self.window_buffer = SignalWindowBuffer(config=WindowConfig())
        self.device_states: dict[str, DeviceState] = {}
        self.smoother = EmaSmoother(alpha=self._training_config()["smoothing"]["ema_alpha_default"])
        self.rule_engine = InterventionRuleEngine(
            config=_load_yaml(backend_config_dir() / "intervention_thresholds.yaml")
        )
        self.history: deque[StateHistoryPoint] = deque(maxlen=HISTORY_MAXLEN)
        self.session_start: datetime | None = None
        self.current_intervention_id: str | None = None
        self._model_cache: dict[str, object] = {}
        self._latest_source_mode: SourceMode = SourceMode.simulated
        self.latest_model_features: dict[str, float | bool] = {}
        self._last_hardware_intervention_id: str | None = None
        self.last_distance_calibration_event_id: str | None = None

    def set_smoothing_alpha(self, alpha: float) -> None:
        self.smoother.alpha = alpha

    def reset(self) -> None:
        """Reset live state at the start of a new simulation run/scenario."""
        self.window_buffer = SignalWindowBuffer(config=WindowConfig())
        self.device_states = {}
        self.smoother.reset()
        self.rule_engine = InterventionRuleEngine(
            config=_load_yaml(backend_config_dir() / "intervention_thresholds.yaml")
        )
        self.session_start = None
        self.current_intervention_id = None
        self.latest_model_features = {}
        self._last_hardware_intervention_id = None
        self.last_distance_calibration_event_id = None

    @staticmethod
    def _training_config() -> dict:
        return _load_yaml(backend_config_dir() / "training.yaml")

    def _get_model(self, model_id: str, artifact_path: str):
        if model_id not in self._model_cache:
            self._model_cache[model_id] = load_artifact(artifact_path)
        return self._model_cache[model_id]

    async def ingest_events(self, events: list[LiveSignalEvent]) -> CurrentState | None:
        if not events:
            return None
        self.last_distance_calibration_event_id = None
        # Phone queues are intentionally replayed after a reconnect. The
        # in-memory channel de-duplicates one live session, but a backend
        # restart loses that cache while SQLite retains the original event.
        # Treat persisted event ids as an idempotent replay, never as a
        # connection-breaking integrity failure.
        new_events: list[LiveSignalEvent] = []
        with session_scope() as session:
            for event in events:
                if session.get(SignalEventRecord, event.event_id) is not None:
                    logger.info("Ignoring replayed persisted signal event: %s", event.event_id)
                    continue
                session.add(
                    SignalEventRecord(
                        event_id=event.event_id,
                        device_id=event.device_id,
                        device_type=event.device_type.value,
                        timestamp=event.timestamp,
                        signal_type=event.signal_type,
                        value=event.value,
                        unit=event.unit,
                        quality=event.quality,
                        source_mode=event.source_mode.value,
                        metadata_json=event.metadata,
                    )
                )
                new_events.append(event)
        if not new_events:
            return None

        for event in new_events:
            if self.session_start is None:
                self.session_start = event.timestamp
            model_signal = normalize_for_model(event)
            if model_signal is not None:
                self.window_buffer.ingest(model_signal.signal_type, event.timestamp, model_signal.value)
            self.device_states[event.device_id] = DeviceState(
                device_id=event.device_id,
                device_type=event.device_type,
                connected=True,
                mode=event.source_mode,
                last_event_timestamp=event.timestamp,
            )
            self._latest_source_mode = event.source_mode

        for event in new_events:
            if event.signal_type != "button.calibrate_distance":
                continue
            baseline = self.window_buffer.calibrate_screen_distance(event.timestamp)
            if baseline is None:
                logger.info("Distance calibration requested before a valid distance sample arrived")
            else:
                self.last_distance_calibration_event_id = event.event_id
                logger.info("Personal screen-distance baseline calibrated at %.1f cm", baseline)
                await hub.broadcast(
                    "device.calibration",
                    {
                        "device_id": event.device_id,
                        "calibration": "screen_distance",
                        "baseline_cm": baseline,
                        "threshold_cm": self.window_buffer.screen_distance_threshold_cm,
                        "timestamp": event.timestamp.isoformat(),
                    },
                )

        for event in new_events:
            if event.signal_type not in {"button.helpful", "button.not_helpful"}:
                continue
            if self.current_intervention_id is None:
                logger.info("Arduino feedback ignored because no intervention is active: %s", event.signal_type)
                continue
            helpful = event.signal_type == "button.helpful"
            with session_scope() as session:
                outcome = intervention_service.record_feedback(
                    session,
                    self.current_intervention_id,
                    InterventionFeedback(accepted=True, dismissed=False, helpful_feedback=helpful),
                )
            if outcome is not None:
                await hub.broadcast("intervention.feedback", json.loads(outcome.model_dump_json()))

        return await self.recompute_and_broadcast(new_events[-1].timestamp)

    async def recompute_and_broadcast(self, now: datetime) -> CurrentState:
        previous_intervention_id = self.current_intervention_id
        state = self.recompute(now)
        await hub.broadcast("dashboard.state", json.loads(state.model_dump_json()))
        await hub.broadcast(
            "signals.model-inputs",
            {
                "features": self.latest_model_features,
                "source_mode": self._latest_source_mode.value,
                "generated_at": now.isoformat(),
            },
        )
        if state.current_intervention_id and state.current_intervention_id != previous_intervention_id:
            await hub.broadcast(
                "intervention.dispatch",
                {"intervention_id": state.current_intervention_id, "trigger_reason": state.state_label},
            )
        return state

    def recompute(self, now: datetime) -> CurrentState:
        window_row = self.window_buffer.flush(now)
        window_row["meeting_within_15_minutes"] = bool(window_row.get("meeting_within_15_minutes", 0) >= 0.5)
        minute_of_day = now.hour * 60 + now.minute
        window_row["time_of_day_sin"] = math.sin(2 * math.pi * minute_of_day / 1440)
        window_row["time_of_day_cos"] = math.cos(2 * math.pi * minute_of_day / 1440)
        if self.session_start is not None:
            window_row["workload_duration_minutes"] = (now - self.session_start).total_seconds() / 60.0
            window_row["continuous_work_minutes"] = window_row["workload_duration_minutes"]
            window_row["minutes_since_break"] = window_row["workload_duration_minutes"]
        self.latest_model_features = dict(window_row)

        target_probabilities: dict[str, float] = {}
        target_feature_coverage: list[float] = []
        active_model_for_explain = None
        with session_scope() as session:
            active_metadata = {
                target.value: registry.get_active_model(session, target.value)
                for target in TargetName
            }
            active_model_ids = {
                target: (metadata.model_id if metadata is not None else None)
                for target, metadata in active_metadata.items()
            }
            accelerated_probabilities = None
            if self.accelerated_backend is not None and self.accelerated_backend.functional:
                if self.accelerated_backend.compatible_with(active_model_ids):
                    try:
                        accelerated_probabilities = self.accelerated_backend.timed_predict(window_row)
                        self.selected_inference_provider = self.accelerated_backend.name
                    except Exception:  # noqa: BLE001 - preserve the verified CPU fallback
                        logger.exception("Accelerated inference failed; using sklearn CPU fallback")
                        self.selected_inference_provider = self.inference_backend.name
                else:
                    self.selected_inference_provider = self.inference_backend.name
            for target in TargetName:
                model_meta = active_metadata[target.value]
                if model_meta is None:
                    continue
                pipeline = self._get_model(model_meta.model_id, model_meta.artifact_path)
                row = pd.DataFrame([{f: window_row.get(f, float("nan")) for f in model_meta.feature_list}])
                if accelerated_probabilities is not None and target.value in accelerated_probabilities:
                    proba = accelerated_probabilities[target.value]
                else:
                    proba = self.inference_backend.timed_predict_proba(pipeline, row)
                target_probabilities[target.value] = proba
                observed = sum(
                    1
                    for feature in model_meta.feature_list
                    if feature in window_row
                    and not (isinstance(window_row[feature], float) and math.isnan(window_row[feature]))
                )
                target_feature_coverage.append(observed / len(model_meta.feature_list))
                if target == TargetName.overload_binary:
                    active_model_for_explain = (pipeline, model_meta, row)

        training_config = self._training_config()
        raw_scores = fuse_dashboard_scores(target_probabilities, training_config["dashboard_score_fusion"])
        smoothed_scores = {k: self.smoother.update(k, v) for k, v in raw_scores.items()}

        decision = self.rule_engine.evaluate(smoothed_scores, window_row, now)
        if decision.should_trigger and self.current_intervention_id is None:
            with session_scope() as session:
                factors = self._contributing_factors(active_model_for_explain)
                out = intervention_service.create_intervention(
                    session,
                    InterventionCreate(
                        estimated_state=smoothed_scores,
                        probable_contributors=[f.feature for f in factors],
                        category=InterventionCategory(decision.category),
                        trigger_reason=decision.trigger_reason or "",
                        pre_intervention_score=smoothed_scores.get("cognitive_load", 0.0),
                        source_mode=self._latest_source_mode,
                    ),
                )
                self.current_intervention_id = out.intervention_id
            self.rule_engine.start_cooldown(decision.category, now)

        factors = self._contributing_factors(active_model_for_explain)
        freshness = {
            d: (now - s.last_event_timestamp).total_seconds()
            for d, s in self.device_states.items()
            if s.last_event_timestamp is not None
        }
        for d, secs in freshness.items():
            if secs > DEVICE_STALE_SECONDS:
                self.device_states[d].connected = False

        state = CurrentState(
            cognitive_load=smoothed_scores.get("cognitive_load", 0.0),
            fatigue_risk=smoothed_scores.get("fatigue_risk", 0.0),
            focus_stability=smoothed_scores.get("focus_stability", 0.0),
            intervention_urgency=smoothed_scores.get("intervention_urgency", 0.0),
            state_label=self._state_label(smoothed_scores),
            confidence=(sum(target_feature_coverage) / len(TargetName) if target_feature_coverage else 0.0),
            source_mode=self._latest_source_mode,
            active_devices=[d for d, s in self.device_states.items() if s.connected],
            signal_freshness_seconds=freshness,
            top_contributing_factors=factors,
            current_intervention_id=self.current_intervention_id,
            recovery_status="recovering" if self.current_intervention_id else None,
            generated_at=now,
        )
        self.history.append(
            StateHistoryPoint(
                timestamp=now,
                cognitive_load=state.cognitive_load,
                fatigue_risk=state.fatigue_risk,
                focus_stability=state.focus_stability,
                intervention_urgency=state.intervention_urgency,
                source_mode=state.source_mode,
            )
        )
        return state

    def _contributing_factors(self, active_model_for_explain):
        if active_model_for_explain is None:
            return []
        pipeline, model_meta, row = active_model_for_explain
        try:
            contributions = explainability.per_prediction_contributions(
                pipeline, model_meta.feature_list, model_meta.algorithm, row
            )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to compute per-prediction contributions")
            return []
        return build_contributing_factors(contributions)

    @staticmethod
    def _state_label(scores: dict[str, float]) -> str:
        load = scores.get("cognitive_load", 0)
        fatigue = scores.get("fatigue_risk", 0)
        focus = scores.get("focus_stability", 100)
        if load > 70:
            return "elevated_load"
        if fatigue > 65:
            return "fatigued"
        if focus < 35:
            return "unstable_focus"
        return "steady"

    def clear_current_intervention(self, intervention_id: str) -> None:
        if self.current_intervention_id == intervention_id:
            self.current_intervention_id = None

    def claim_hardware_intervention_announcement(self) -> bool:
        """Return True exactly once for each newly active intervention."""
        if self.current_intervention_id is None:
            self._last_hardware_intervention_id = None
            return False
        if self.current_intervention_id == self._last_hardware_intervention_id:
            return False
        self._last_hardware_intervention_id = self.current_intervention_id
        return True

    def get_history(self, minutes: int = 15) -> StateHistory:
        cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
        points = [p for p in self.history if p.timestamp >= cutoff.astimezone(p.timestamp.tzinfo or UTC)]
        return StateHistory(points=points)

    def device_state_list(self) -> list[DeviceState]:
        return list(self.device_states.values())


_service: LiveStateService | None = None


def get_live_state_service() -> LiveStateService:
    global _service
    if _service is None:
        from app.inference.accelerated_backend import get_accelerated_backend
        from app.inference.backend import get_default_backend

        _service = LiveStateService(get_default_backend(), get_accelerated_backend())
    return _service
