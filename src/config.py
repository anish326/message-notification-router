import os
from typing import Literal, List, Set
from pydantic import BaseModel, Field

# Constants & Allowed Enums
ALLOWED_ACTIONS: Set[str] = {"notify", "digest", "mute"}
ALLOWED_MESSAGE_TYPES: Set[str] = {
    "personal", "urgent", "event", "payment",
    "business_update", "promotion", "greeting",
    "forward", "spam", "scam", "unknown"
}

class RoutingPrediction(BaseModel):
    message_id: str
    action: Literal["notify", "digest", "mute"]
    message_type: Literal[
        "personal", "urgent", "event", "payment",
        "business_update", "promotion", "greeting",
        "forward", "spam", "scam", "unknown"
    ]
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_message_ids: str = Field(default="none")

    def to_csv_dict(self):
        return {
            "message_id": self.message_id,
            "action": self.action,
            "message_type": self.message_type,
            "reason": self.reason,
            "confidence": round(self.confidence, 4),
            "evidence_message_ids": self.evidence_message_ids if self.evidence_message_ids else "none"
        }
