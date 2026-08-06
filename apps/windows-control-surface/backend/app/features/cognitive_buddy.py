"""Consent-first Cognitive Buddy intervention policy.

It never diagnoses a person or automatically starts guided breathing. The
returned command is an orchestration recommendation for the phone/dashboard
and optional Arduino pixels.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class BuddyState(StrEnum):
    support_available = "support_available"
    guided_breathing_ready = "guided_breathing_ready"
    breathing_together = "breathing_together"
    ambient_support_active = "ambient_support_active"
    recovery_complete = "recovery_complete"
    meeting_safe = "meeting_safe"


@dataclass(frozen=True)
class BuddyDecisionInput:
    cognitive_load_score: float
    confidence_score: float
    meeting_safe_mode: bool = True
    audio_allowed: bool = False
    phone_connected: bool = True
    arduino_connected: bool = False
    user_has_accepted_breathing: bool = False
    user_has_dismissed_breathing: bool = False
    preferred_intervention: str = "guided_breathing"
    ambient_support_allowed: bool = True


@dataclass(frozen=True)
class BuddyDecision:
    phone_prompt_state: BuddyState
    buddy_message: str
    breathing_state: str
    arduino_command: str | None
    audio_action: str
    dashboard_status: str
    requires_user_acceptance: bool

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def decide_buddy_support(value: BuddyDecisionInput) -> BuddyDecision:
    audio_allowed = value.audio_allowed and not value.meeting_safe_mode
    if value.user_has_accepted_breathing and value.phone_connected:
        return BuddyDecision(BuddyState.breathing_together, "I'm with you. Slowly breathe in.", "active", "BREATHING:START" if value.arduino_connected else None, "local_cue" if audio_allowed else "none", "Breathing started from phone", False)
    if value.user_has_dismissed_breathing or not value.phone_connected:
        command = "BUDDY:AMBIENT_ONLY" if value.arduino_connected and value.ambient_support_allowed else None
        return BuddyDecision(BuddyState.ambient_support_active, "Quiet support is active.", "not_started", command, "none", "Ambient support active", False)
    if value.confidence_score < 0.55 or value.cognitive_load_score < 0.60:
        return BuddyDecision(BuddyState.support_available, "A short reset may help.", "not_started", None, "none", "Quiet support is available", True)
    if value.meeting_safe_mode:
        return BuddyDecision(BuddyState.meeting_safe, "Load may be rising. Want a quiet 60-second reset?", "waiting_for_acceptance", None, "none", "Meeting-safe mode active; waiting for user acceptance", True)
    return BuddyDecision(BuddyState.guided_breathing_ready, "I'm here. Want to take one breath together?", "waiting_for_acceptance", None, "none", "Guided breathing offered", True)
