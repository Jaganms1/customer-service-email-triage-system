"""
schemas.py — Pydantic v2 models for Mumzworld CS Triage.
"""

from pydantic import BaseModel, Field
from typing import Literal, Optional
from enum import Enum


class Language(str, Enum):
    EN = "en"
    AR = "ar"
    UNKNOWN = "unknown"


class Intent(str, Enum):
    RETURN = "return"
    EXCHANGE = "exchange"
    STORE_CREDIT = "store_credit"
    SHIPPING_INQUIRY = "shipping_inquiry"
    PRODUCT_QUERY = "product_query"
    COMPLAINT = "complaint"
    ESCALATE = "escalate"
    SPAM = "spam"
    UNCLEAR = "unclear"


class UrgencyLevel(int, Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class TriageResult(BaseModel):
    language: Language
    intent: Intent
    urgency: UrgencyLevel
    urgency_reasoning: str = Field(
        ..., description="One sentence explaining the urgency score"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Model confidence in classification, 0.0 to 1.0"
    )
    suggested_reply: Optional[str] = Field(
        None,
        description=(
            "Draft reply in the same language as input. "
            "Null if intent is UNCLEAR or SPAM or confidence < 0.4"
        ),
    )
    needs_human_review: bool = Field(
        ...,
        description="True if confidence < 0.5 or intent is ESCALATE or UNCLEAR",
    )
    refusal_reason: Optional[str] = Field(
        None,
        description=(
            "If the model cannot classify or reply, explain why here. Otherwise null."
        ),
    )


class TriageRequest(BaseModel):
    """Request body for POST /triage."""

    email: str = Field(..., description="Raw customer email text")
