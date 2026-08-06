from app.features.cognitive_buddy import BuddyDecisionInput, decide_buddy_support


def test_meeting_safe_disables_audio_and_requires_acceptance() -> None:
    decision = decide_buddy_support(BuddyDecisionInput(cognitive_load_score=0.8, confidence_score=0.9, meeting_safe_mode=True, audio_allowed=True))
    assert decision.audio_action == "none"
    assert decision.requires_user_acceptance


def test_dismissal_uses_ambient_only_when_arduino_available() -> None:
    decision = decide_buddy_support(BuddyDecisionInput(cognitive_load_score=0.8, confidence_score=0.9, arduino_connected=True, user_has_dismissed_breathing=True))
    assert decision.arduino_command == "BUDDY:AMBIENT_ONLY"
    assert decision.breathing_state == "not_started"


def test_low_confidence_does_not_trigger_strong_intervention() -> None:
    decision = decide_buddy_support(BuddyDecisionInput(cognitive_load_score=0.9, confidence_score=0.2))
    assert decision.breathing_state == "not_started"
    assert decision.arduino_command is None
