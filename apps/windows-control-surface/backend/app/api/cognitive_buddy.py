from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.features.cognitive_buddy import BuddyDecisionInput, decide_buddy_support

router = APIRouter(prefix="/api/v1/cognitive-buddy", tags=["cognitive-buddy"])


class BuddyDecisionRequest(BaseModel):
    cognitive_load_score: float = Field(ge=0, le=1)
    confidence_score: float = Field(ge=0, le=1)
    meeting_safe_mode: bool = True
    audio_allowed: bool = False
    phone_connected: bool = True
    arduino_connected: bool = False
    user_has_accepted_breathing: bool = False
    user_has_dismissed_breathing: bool = False
    preferred_intervention: str = "guided_breathing"
    ambient_support_allowed: bool = True


@router.post("/decide")
def decide(body: BuddyDecisionRequest) -> dict[str, object]:
    """Return a transparent recommendation; this endpoint never starts breathing."""
    return decide_buddy_support(BuddyDecisionInput(**body.model_dump())).as_dict()
