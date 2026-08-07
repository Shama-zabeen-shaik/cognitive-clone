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
from uuid import uuid4
from collections import deque
from datetime import UTC, datetime, timedelta

import pandas as pd
import yaml
from sqlalchemy import select

from app.core.paths import backend_config_dir
from app.features.windowing import SignalWindowBuffer, WindowConfig
from app.inference.backend import InferenceBackend
from app.inference.fusion import fuse_dashboard_scores
from app.inference.intervention_rules import InterventionRuleEngine
from app.inference.smoothing import EmaSmoother
from app.models import explainability, registry
from app.models.registry import load_artifact
from app.schemas.dashboard import (
    ConfidenceBreakdown,
    ContextEvent,
    CurrentState,
    DeviceContribution,
    DeviceMetric,
    EdgeProof,
    LiveEvidence,
    StateHistory,
    StateHistoryPoint,
    SupportRecommendation,
)
from app.schemas.events import DeviceState, LiveSignalEvent, SourceMode
from app.schemas.interventions import InterventionCategory, InterventionCreate
from app.schemas.models import TargetName
from app.services import intervention_service
from app.services.explanation_language import build_contributing_factors
from app.services.websocket_hub import hub
from app.storage.db import session_scope
from app.storage.orm import SignalEventRecord

logger = logging.getLogger(__name__)

DEVICE_STALE_SECONDS = 90
DEVICE_STALE_SECONDS_BY_TYPE = {
    # The phone publishes privacy-preserving five-minute window summaries.
    # Real Android power management can stretch the nominal one-minute
    # cadence, so keep the modality available between valid summaries while
    # continuing to show its exact age in the dashboard.
    "phone": 300,
}
HISTORY_MAXLEN = 2000
EXPECTED_CONTEXT_MODALITIES = {
    "phone": "phone",
    "rb3_vision": "rb3_vision",
    "arduino": "arduino",
    "watch": "watch",
}


def _load_yaml(path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class LiveStateService:
    def __init__(self, inference_backend: InferenceBackend) -> None:
        self.inference_backend = inference_backend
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
        self._latest_device_quality: dict[str, float] = {}
        self._latest_device_baseline_maturity: dict[str, float] = {}
        self._manual_support_until: datetime | None = None
        self.context_events: deque[ContextEvent] = deque(maxlen=40)
        self._context_event_states: dict[str, str | None] = {}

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
        self._latest_device_quality = {}
        self._latest_device_baseline_maturity = {}
        self._manual_support_until = None
        self.context_events.clear()
        self._context_event_states = {}

    @staticmethod
    def _training_config() -> dict:
        return _load_yaml(backend_config_dir() / "training.yaml")

    def _get_model(self, model_id: str, artifact_path: str):
        if model_id not in self._model_cache:
            self._model_cache[model_id] = load_artifact(artifact_path)
        return self._model_cache[model_id]

    @staticmethod
    def _stale_seconds_for_type(device_type: str) -> int:
        return DEVICE_STALE_SECONDS_BY_TYPE.get(device_type, DEVICE_STALE_SECONDS)

    async def ingest_events(self, events: list[LiveSignalEvent]) -> set[str]:
        if not events:
            return set()

        # Devices replay their offline queue after reconnecting. Persisted
        # event IDs are the durable idempotency boundary across WebSocket
        # sessions; the per-channel in-memory cache only covers one session.
        unique_events: list[LiveSignalEvent] = []
        seen_ids: set[str] = set()
        for event in events:
            if event.event_id not in seen_ids:
                unique_events.append(event)
                seen_ids.add(event.event_id)

        with session_scope() as session:
            existing_ids = set(
                session.scalars(
                    select(SignalEventRecord.event_id).where(
                        SignalEventRecord.event_id.in_(seen_ids)
                    )
                ).all()
            )
            new_events = [event for event in unique_events if event.event_id not in existing_ids]
            for event in new_events:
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
        if not new_events:
            logger.info("Ignored %s already-persisted signal event(s)", len(unique_events))
            return set()

        for event in new_events:
            if self.session_start is None:
                self.session_start = event.timestamp
            self.window_buffer.ingest(event.signal_type, event.timestamp, event.value)
            self.device_states[event.device_id] = DeviceState(
                device_id=event.device_id,
                device_type=event.device_type,
                connected=True,
                mode=event.source_mode,
                last_event_timestamp=event.timestamp,
            )
            self._latest_device_quality[event.device_id] = event.quality
            maturity = event.metadata.get("baseline_maturity")
            if isinstance(maturity, (int, float)):
                self._latest_device_baseline_maturity[event.device_id] = max(0.0, min(1.0, float(maturity)))
            self._latest_source_mode = event.source_mode

        await self.recompute_and_broadcast(new_events[-1].timestamp)
        return {event.event_id for event in new_events}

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
        active_model_for_explain = None
        with session_scope() as session:
            for target in TargetName:
                model_meta = registry.get_active_model(session, target.value)
                if model_meta is None:
                    continue
                pipeline = self._get_model(model_meta.model_id, model_meta.artifact_path)
                row = pd.DataFrame([{f: window_row.get(f, float("nan")) for f in model_meta.feature_list}])
                proba = self.inference_backend.timed_predict_proba(pipeline, row)
                target_probabilities[target.value] = proba
                if target == TargetName.overload_binary:
                    active_model_for_explain = (pipeline, model_meta, row)

        training_config = self._training_config()
        raw_scores = fuse_dashboard_scores(target_probabilities, training_config["dashboard_score_fusion"])
        smoothed_scores = {k: self.smoother.update(k, v) for k, v in raw_scores.items()}

        freshness = {
            d: max(0.0, (now - s.last_event_timestamp).total_seconds())
            for d, s in self.device_states.items()
            if s.last_event_timestamp is not None
        }
        for d, secs in freshness.items():
            state = self.device_states[d]
            state.connected = secs <= self._stale_seconds_for_type(state.device_type.value)

        confidence, confidence_breakdown = self._confidence(target_probabilities, freshness)
        evidence = self._live_evidence(window_row, freshness)
        attention_sources = {item.device_type for item in evidence if item.tone == "attention"}
        phase = self._orchestration_phase(smoothed_scores, confidence, attention_sources)

        decision = self.rule_engine.evaluate(smoothed_scores, window_row, now)
        context_is_sufficient = confidence >= 0.65 and len(attention_sources) >= 2
        if decision.should_trigger and context_is_sufficient and self.current_intervention_id is None:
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
        if self.current_intervention_id is not None:
            phase = "support_active"
        recommendation = self._support_recommendation(phase, evidence)
        self._capture_context_events(now, window_row, smoothed_scores, confidence)

        state = CurrentState(
            cognitive_load=smoothed_scores.get("cognitive_load", 0.0),
            fatigue_risk=smoothed_scores.get("fatigue_risk", 0.0),
            focus_stability=smoothed_scores.get("focus_stability", 0.0),
            intervention_urgency=smoothed_scores.get("intervention_urgency", 0.0),
            state_label=self._state_label(smoothed_scores),
            confidence=confidence,
            confidence_breakdown=confidence_breakdown,
            orchestration_phase=phase,
            source_mode=self._latest_source_mode,
            active_devices=[d for d, s in self.device_states.items() if s.connected],
            signal_freshness_seconds=freshness,
            top_contributing_factors=factors,
            live_evidence=evidence,
            device_contributions=self._device_contributions(window_row, freshness, smoothed_scores),
            context_events=list(self.context_events),
            support_recommendation=recommendation,
            edge_proof=EdgeProof(
                inference_latency_ms=self.inference_backend.latency_stats.last_latency_ms,
            ),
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

    @staticmethod
    def _finite_value(features: dict[str, float | bool], name: str) -> float | None:
        value = features.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        value = float(value)
        return value if math.isfinite(value) else None

    def _freshness_by_type(self, freshness: dict[str, float]) -> dict[str, float]:
        by_type: dict[str, float] = {}
        for device_id, seconds in freshness.items():
            state = self.device_states.get(device_id)
            if state is None:
                continue
            key = state.device_type.value
            by_type[key] = min(seconds, by_type.get(key, seconds))
        return by_type

    def _confidence(
        self,
        target_probabilities: dict[str, float],
        freshness: dict[str, float],
    ) -> tuple[float, ConfidenceBreakdown]:
        fresh_ids = [
            device_id
            for device_id, seconds in freshness.items()
            if device_id in self.device_states
            and seconds <= self._stale_seconds_for_type(self.device_states[device_id].device_type.value)
        ]
        fresh_types = {
            self.device_states[device_id].device_type.value
            for device_id in fresh_ids
            if device_id in self.device_states
        } & set(EXPECTED_CONTEXT_MODALITIES)
        expected = len(EXPECTED_CONTEXT_MODALITIES)
        coverage = len(fresh_types) / expected
        # Collapse duplicate sessions/device IDs into their physical modality.
        # Otherwise a reconnecting watch could silently count twice.
        quality_by_type: dict[str, float] = {}
        maturity_by_type: dict[str, float] = {}
        for device_id in fresh_ids:
            state = self.device_states.get(device_id)
            if state is None or state.device_type.value not in fresh_types:
                continue
            device_type = state.device_type.value
            quality_by_type[device_type] = max(
                quality_by_type.get(device_type, 0.0),
                self._latest_device_quality.get(device_id, 0.0),
            )
            maturity_by_type[device_type] = max(
                maturity_by_type.get(device_type, 0.0),
                self._latest_device_baseline_maturity.get(device_id, 0.0),
            )
        quality = sum(quality_by_type.values()) / len(fresh_types) if fresh_types else 0.0
        cross_modal = max(0.0, (len(fresh_types) - 1) / max(1, expected - 1))
        # A modality that does not yet report baseline maturity contributes
        # zero instead of allowing one mature device to imply a mature system.
        baseline = sum(maturity_by_type.values()) / len(fresh_types) if fresh_types else 0.0
        # Current models are research prototypes. Model availability supports
        # confidence, but can never dominate fresh cross-device evidence.
        model_support = min(0.5, len(target_probabilities) / max(1, len(TargetName)) * 0.5)
        overall = (
            0.35 * coverage
            + 0.20 * quality
            + 0.20 * cross_modal
            + 0.15 * baseline
            + 0.10 * model_support
        )
        if not fresh_types:
            overall = 0.0
        breakdown = ConfidenceBreakdown(
            modality_coverage=coverage,
            signal_quality=quality,
            cross_modal_support=cross_modal,
            baseline_maturity=baseline,
            model_support=model_support,
            fresh_modalities=len(fresh_types),
            expected_modalities=expected,
        )
        return max(0.0, min(1.0, overall)), breakdown

    def _live_evidence(
        self,
        features: dict[str, float | bool],
        freshness: dict[str, float],
    ) -> list[LiveEvidence]:
        by_type = self._freshness_by_type(freshness)
        evidence: list[LiveEvidence] = []

        def add(
            device_type: str,
            category: str,
            label: str,
            display_value: str,
            statement: str,
            tone: str = "neutral",
        ) -> None:
            age = by_type.get(device_type)
            if age is None or age > self._stale_seconds_for_type(device_type):
                return
            evidence.append(
                LiveEvidence(
                    device_type=device_type,
                    category=category,
                    label=label,
                    display_value=display_value,
                    statement=statement,
                    tone=tone,
                    freshness_seconds=age,
                )
            )

        distance = self._finite_value(features, "screen_distance_mean_cm")
        if distance is not None:
            close = distance < 45
            add(
                "arduino",
                "workspace",
                "Proximity estimate",
                f"{distance:.0f} cm · uncalibrated",
                "The uncalibrated proximity estimate is closer than the current comfort reference."
                if close else "The uncalibrated proximity estimate is within the current comfort reference.",
                "attention" if close else "supportive",
            )
        temperature = self._finite_value(features, "ambient_temperature_mean_c")
        if temperature is not None:
            warm = temperature > 27 or temperature < 18
            add(
                "arduino",
                "workspace",
                "Room temperature",
                f"{temperature:.1f}°C",
                "Workspace temperature is outside the current comfort band."
                if warm else "Workspace temperature is inside the current comfort band.",
                "attention" if warm else "supportive",
            )
        humidity = self._finite_value(features, "ambient_humidity_mean_percent")
        if humidity is not None:
            uncomfortable = humidity < 30 or humidity > 70
            add(
                "arduino",
                "workspace",
                "Relative humidity",
                f"{humidity:.0f}%",
                "Humidity is outside the current comfort band."
                if uncomfortable else "Humidity is inside the current comfort band.",
                "attention" if uncomfortable else "supportive",
            )

        present = self._finite_value(features, "person_present_ratio")
        slouch = self._finite_value(features, "slouch_score_mean")
        head_forward = self._finite_value(features, "head_forward_score_mean")
        if present is not None and present >= 0.2:
            posture_score = max(slouch or 0.0, head_forward or 0.0)
            posture_attention = posture_score >= 0.35
            posture_label = "Forward posture" if (head_forward or 0) >= (slouch or 0) else "Posture deviation"
            add(
                "rb3_vision",
                "posture",
                posture_label,
                f"{posture_score * 100:.0f}%",
                "A sustained posture change is adding useful context."
                if posture_attention else "Posture is currently near the learned neutral range.",
                "attention" if posture_attention else "supportive",
            )
        elif present is not None:
            add(
                "rb3_vision",
                "presence",
                "Workspace presence",
                "Away",
                "RB3 currently sees an unoccupied workspace; posture is not inferred.",
                "neutral",
            )

        other_people = self._finite_value(features, "other_people_count")
        if other_people is not None:
            count = max(0, int(round(other_people)))
            add(
                "rb3_vision",
                "presence",
                "People nearby",
                "No other people around"
                if count == 0
                else f"{count} other {'person' if count == 1 else 'people'} around",
                "RB3 counts generic person detections and subtracts one for the main user; it does not identify anyone.",
                "attention" if count else "supportive",
            )

        sound_level = self._finite_value(features, "sound_level_dbfs")
        sound_state = self._finite_value(features, "sound_state")
        if sound_level is not None and sound_state is not None:
            sound_label = (
                "Louder than usual" if sound_state >= 0.5
                else "Quieter than usual" if sound_state <= -0.5
                else "Within usual range"
            )
            add(
                "rb3_vision",
                "environment",
                "Sound environment",
                sound_label,
                f"Relative microphone level is {sound_level:.0f} dBFS; raw audio is discarded on RB3.",
                "attention" if abs(sound_state) >= 0.5 else "supportive",
            )

        light_state = self._finite_value(features, "ambient_light_state")
        brightness = self._finite_value(features, "ambient_brightness")
        if light_state is not None:
            light_label = (
                "Brighter than usual" if light_state >= 0.5
                else "Darker than usual" if light_state <= -0.5
                else "Within usual range"
            )
            add(
                "rb3_vision",
                "environment",
                "Lighting",
                light_label,
                f"The local brightness index is {brightness:.2f}; it is relative and not calibrated lux."
                if brightness is not None else "Lighting is compared with the learned local pattern.",
                "attention" if abs(light_state) >= 0.5 else "supportive",
            )

        scene_motion = self._finite_value(features, "sudden_movement_detected")
        if scene_motion is not None:
            sudden = scene_motion >= 0.5
            add(
                "rb3_vision",
                "movement",
                "Scene movement",
                "Sudden movement" if sudden else "Routine movement",
                "Scene movement rose above its recent baseline." if sudden else "Movement remains within the recent room pattern.",
                "attention" if sudden else "neutral",
            )

        prolonged = self._finite_value(features, "prolonged_state_detected")
        state_seconds = self._finite_value(features, "same_state_duration_seconds")
        if prolonged is not None and state_seconds is not None:
            is_long = prolonged >= 0.5
            add(
                "rb3_vision",
                "posture",
                "Time in current state",
                f"{state_seconds / 60:.0f} min",
                "The same low-movement posture state has continued beyond the configured rest interval."
                if is_long else "The duration of the current posture state is being tracked locally.",
                "attention" if is_long else "neutral",
            )

        movement = self._finite_value(features, "movement_level")
        hr_delta = self._finite_value(features, "heart_rate_delta_from_baseline")
        skin_delta = self._finite_value(features, "skin_temp_relative_to_baseline")
        if hr_delta is not None:
            rising = hr_delta > 5
            add(
                "watch",
                "body",
                "Heart-rate trend",
                f"{hr_delta:+.0f} bpm",
                "Heart rate is above the personal baseline while context is being assembled."
                if rising else "Heart rate is close to the current personal baseline.",
                "attention" if rising else "neutral",
            )
        elif movement is not None:
            add(
                "watch",
                "body",
                "Activity pattern",
                "Low" if movement < 0.2 else "Active",
                "The watch is contributing movement context.",
                "neutral",
            )
        if skin_delta is not None:
            add(
                "watch",
                "body",
                "Wrist temperature trend",
                f"{skin_delta:+.1f}°C",
                "Wrist temperature is shown relative to the personal baseline, not as core body temperature.",
                "neutral",
            )

        interruption = self._finite_value(features, "interruption_score")
        engagement = self._finite_value(features, "phone_engagement_score")
        phone_value = interruption if interruption is not None else engagement
        if phone_value is not None:
            high = phone_value >= 0.6
            add(
                "phone",
                "digital_context",
                "Digital interruption load",
                "Elevated" if high else "Quiet",
                "Recent phone interactions are adding context."
                if high else "The phone context is currently quiet.",
                "attention" if high else "supportive",
            )

        return evidence

    def _orchestration_phase(
        self,
        scores: dict[str, float],
        confidence: float,
        attention_sources: set[str],
    ) -> str:
        now = datetime.now(UTC)
        if self._manual_support_until is not None and now >= self._manual_support_until:
            self._manual_support_until = None
        if self.current_intervention_id is not None or self._manual_support_until is not None:
            return "support_active"
        if scores.get("intervention_urgency", 0.0) >= 65 and confidence >= 0.65 and len(attention_sources) >= 2:
            return "support_ready"
        if len(attention_sources) >= 2 and confidence >= 0.5:
            return "pattern_confirmed"
        if attention_sources or scores.get("cognitive_load", 0.0) >= 55:
            return "context_assembling"
        return "observing"

    def start_manual_support(self, duration_seconds: int, now: datetime | None = None) -> None:
        started = now or datetime.now(UTC)
        self._manual_support_until = started + timedelta(seconds=duration_seconds)

    def clear_manual_support(self) -> None:
        self._manual_support_until = None

    @staticmethod
    def _support_recommendation(phase: str, evidence: list[LiveEvidence]) -> SupportRecommendation:
        if phase == "support_active":
            return SupportRecommendation(
                mode="guided_breathing",
                title="Your reset is in motion",
                message="Phone guidance, watch haptics and ambient light can stay synchronized while you breathe.",
                available=True,
            )
        if phase == "support_ready":
            return SupportRecommendation(
                mode="guided_breathing",
                title="A quiet reset is ready",
                message="Multiple fresh signals align. Start one guided breath when it feels useful.",
                available=True,
            )
        if phase == "pattern_confirmed":
            return SupportRecommendation(
                mode="posture_and_breath",
                title="A small adjustment may help",
                message="The pattern is consistent across more than one device. Support remains entirely optional.",
                available=True,
            )
        if phase == "context_assembling":
            return SupportRecommendation(
                mode="observe",
                title="Gathering a little more context",
                message=(
                    "One pattern has shifted. The Cognitive Clone is checking other available "
                    "devices before interrupting."
                ),
            )
        live_count = len(evidence)
        return SupportRecommendation(
            mode="observe",
            title="No interruption needed",
            message=f"{live_count} live signals are quietly maintaining the current context.",
        )

    def _rb3_context_metrics(self, features: dict[str, float | bool]) -> list[DeviceMetric]:
        other_people = int(round(self._finite_value(features, "other_people_count") or 0.0))
        sound_level = self._finite_value(features, "sound_level_dbfs")
        sound_state = self._finite_value(features, "sound_state") or 0.0
        light_state = self._finite_value(features, "ambient_light_state") or 0.0
        motion = self._finite_value(features, "motion_load")
        person_count = self._finite_value(features, "person_count")
        present_ratio = self._finite_value(features, "person_present_ratio")
        sudden = (self._finite_value(features, "sudden_movement_detected") or 0.0) >= 0.5
        posture = max(
            self._finite_value(features, "slouch_score_mean") or 0.0,
            self._finite_value(features, "head_forward_score_mean") or 0.0,
        )
        state_seconds = self._finite_value(features, "same_state_duration_seconds") or 0.0

        people_label = (
            "No other people around"
            if other_people == 0
            else f"{other_people} other {'person' if other_people == 1 else 'people'} around"
        )
        sound_label = "Unavailable"
        sound_tone = "neutral"
        if sound_level is not None:
            sound_label = (
                "Louder than usual" if sound_state >= 0.5
                else "Quieter than usual" if sound_state <= -0.5
                else "Within usual range"
            )
            sound_tone = "attention" if abs(sound_state) >= 0.5 else "supportive"
        light_label = (
            "Brighter than usual" if light_state >= 0.5
            else "Darker than usual" if light_state <= -0.5
            else "Within usual range"
        )
        person_present = (person_count or 0.0) >= 1.0 or (present_ratio or 0.0) >= 0.2
        posture_label = "Away" if not person_present else (
            f"Deviation {posture * 100:.0f}%" if posture >= 0.35 else "Near neutral"
        )
        duration_label = (
            f"{state_seconds / 60:.0f} min in current state"
            if state_seconds >= 60 else f"{state_seconds:.0f} sec in current state"
        )
        return [
            DeviceMetric(label="People nearby", value=people_label, tone="attention" if other_people else "supportive"),
            DeviceMetric(label="Sound environment", value=sound_label, tone=sound_tone),
            DeviceMetric(label="Lighting", value=light_label, tone="attention" if abs(light_state) >= 0.5 else "supportive"),
            DeviceMetric(label="Posture", value=posture_label, tone="attention" if posture >= 0.35 else "supportive"),
            DeviceMetric(label="Time in current state", value=duration_label),
            DeviceMetric(
                label="Scene movement",
                value="Sudden movement detected" if sudden else "Routine movement",
                tone="attention" if sudden else "neutral",
            ),
            DeviceMetric(
                label="Motion index",
                value=f"{motion * 100:.0f}%" if motion is not None else "Waiting",
            ),
        ]

    def _capture_context_events(
        self,
        now: datetime,
        features: dict[str, float | bool],
        scores: dict[str, float],
        confidence: float,
    ) -> None:
        other_people = int(round(self._finite_value(features, "other_people_count") or 0.0))
        sound_state = self._finite_value(features, "sound_state")
        light_state = self._finite_value(features, "ambient_light_state")
        sudden = (self._finite_value(features, "sudden_movement_detected") or 0.0) >= 0.5
        prolonged = (self._finite_value(features, "prolonged_state_detected") or 0.0) >= 0.5
        posture = max(
            self._finite_value(features, "slouch_score_mean") or 0.0,
            self._finite_value(features, "head_forward_score_mean") or 0.0,
        )

        candidates: dict[str, tuple[str, str, str] | None] = {
            "people": (
                f"count:{other_people}",
                "Other people entered the workspace",
                f"RB3 detected {other_people} other {'person' if other_people == 1 else 'people'} around the main user.",
            ) if other_people > 0 else None,
            "sound": (
                "loud",
                "The surroundings became unusually loud",
                "Ambient sound remained above the learned room pattern; no audio was retained.",
            ) if sound_state is not None and sound_state >= 0.5 else (
                "quiet",
                "The surroundings became unusually quiet",
                "Ambient sound remained below the learned routine-room pattern; no audio was retained.",
            ) if sound_state is not None and sound_state <= -0.5 else None,
            "lighting": (
                "bright",
                "The surroundings became unusually bright",
                "Camera luminance moved above the learned room pattern; this is a relative brightness index, not lux.",
            ) if light_state is not None and light_state >= 0.5 else (
                "dark",
                "The surroundings became unusually dark",
                "Camera luminance moved below the learned room pattern; this is a relative brightness index, not lux.",
            ) if light_state is not None and light_state <= -0.5 else None,
            "movement": (
                "sudden",
                "Sudden movement was detected",
                "Scene motion briefly rose well above the recent local baseline.",
            ) if sudden else None,
            "posture": (
                "deviation",
                "Posture moved away from the neutral reference",
                "The on-device posture proxy detected a sustained shoulder/head geometry change.",
            ) if posture >= 0.35 else None,
            "prolonged_state": (
                "prolonged",
                "A long period without a meaningful rest was detected",
                "The main user remained in the same low-movement posture state beyond the configured interval.",
            ) if prolonged else None,
        }

        snapshot = self._rb3_context_metrics(features)
        for category, candidate in candidates.items():
            state_key = candidate[0] if candidate else None
            previous = self._context_event_states.get(category)
            self._context_event_states[category] = state_key
            if candidate is None or state_key == previous:
                continue
            _, title, summary = candidate
            self.context_events.appendleft(
                ContextEvent(
                    event_id=f"rb3-{uuid4()}",
                    occurred_at=now,
                    title=title,
                    summary=summary,
                    category=category,
                    load_at_event=max(0.0, min(100.0, scores.get("cognitive_load", 0.0))),
                    confidence=confidence,
                    metrics=snapshot,
                )
            )

    def _device_contributions(
        self,
        features: dict[str, float | bool],
        freshness: dict[str, float],
        scores: dict[str, float],
    ) -> list[DeviceContribution]:
        by_type = self._freshness_by_type(freshness)

        def status_for(device_type: str) -> tuple[bool, str, float | None]:
            age = by_type.get(device_type)
            if age is None:
                return False, "offline", None
            if age <= self._stale_seconds_for_type(device_type):
                return True, "live", age
            return False, "stale", age

        def metric(label: str, value: str, tone: str = "neutral") -> DeviceMetric:
            return DeviceMetric(label=label, value=value, tone=tone)

        contributions = [
            DeviceContribution(
                device_type="laptop",
                device_name="Snapdragon X Elite",
                role="Local fusion and orchestration",
                connected=True,
                status="local",
                freshness_seconds=0.0,
                metrics=[
                    metric("Cognitive-load proxy", f"{scores.get('cognitive_load', 0):.0f}/100"),
                    metric(
                        "Inference",
                        f"{self.inference_backend.latency_stats.last_latency_ms:.1f} ms"
                        if self.inference_backend.latency_stats.last_latency_ms is not None else "Warming up",
                    ),
                ],
            )
        ]

        device_specs = [
            ("watch", "Galaxy Watch 7", "Body and activity context"),
            ("rb3_vision", "RB3 Gen 2", "Posture and environmental context"),
            ("arduino", "Arduino UNO Q", "Workspace sensing and ambient response"),
            ("phone", "Galaxy phone", "Consent, guidance and digital context"),
        ]
        for device_type, name, role in device_specs:
            connected, status, age = status_for(device_type)
            metrics: list[DeviceMetric] = []
            if device_type == "watch":
                hr = self._finite_value(features, "heart_rate_delta_from_baseline")
                skin = self._finite_value(features, "skin_temp_relative_to_baseline")
                metrics = [
                    metric("Heart-rate trend", f"{hr:+.0f} bpm" if hr is not None else "Building baseline"),
                    metric("Wrist temperature", f"{skin:+.1f}°C trend" if skin is not None else "Building baseline"),
                ]
            elif device_type == "rb3_vision":
                metrics = self._rb3_context_metrics(features)
            elif device_type == "arduino":
                distance = self._finite_value(features, "screen_distance_mean_cm")
                temperature = self._finite_value(features, "ambient_temperature_mean_c")
                humidity = self._finite_value(features, "ambient_humidity_mean_percent")
                metrics = [
                    metric(
                        "Distance from screen",
                        f"{distance:.0f} cm" if distance is not None else "Waiting",
                    ),
                    metric(
                        "Room temperature",
                        f"{temperature:.1f}°C" if temperature is not None else "Waiting",
                    ),
                    metric(
                        "Relative humidity",
                        f"{humidity:.0f}% RH" if humidity is not None else "Waiting",
                    ),
                ]
            elif device_type == "phone":
                interruptions = self._finite_value(features, "interruption_score")
                metrics = [
                    metric(
                        "Digital context",
                        "Quiet" if interruptions is not None and interruptions < 0.6 else "Active",
                    ),
                    metric("Support surface", "Ready" if connected else "Reconnect needed"),
                ]
            contributions.append(
                DeviceContribution(
                    device_type=device_type,
                    device_name=name,
                    role=role,
                    connected=connected,
                    status=status,
                    freshness_seconds=age,
                    metrics=metrics,
                )
            )
        return contributions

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
        available_features = {
            feature
            for feature in model_meta.feature_list
            if feature in row.columns and pd.notna(row.iloc[0][feature])
        }
        contributions = [
            contribution
            for contribution in contributions
            if str(contribution.get("feature")) in available_features
        ]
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
        from app.inference.backend import get_default_backend

        _service = LiveStateService(get_default_backend())
    return _service
