"""Pydantic schemas for unauthenticated public workshop feedback."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings
from app.core.text_utils import strip_control_chars
from app.schemas.feedback import _validate_strict_rating


class PublicWorkshopInfoResponse(BaseModel):
    """Non-sensitive workshop details displayed on the public feedback page."""

    model_config = ConfigDict(from_attributes=True)

    title: str
    subtitle: Optional[str] = None
    venue: Optional[str] = None
    start_date: datetime
    end_date: datetime
    organizer_department: Optional[str] = None
    institution_name: Optional[str] = None


class PublicFeedbackSubmitRequest(BaseModel):
    """Public participant feedback submission (rejects unknown fields such as participant_id)."""

    model_config = ConfigDict(extra="forbid")

    overall_rating: int = Field(..., ge=1, le=5)
    content_rating: int = Field(..., ge=1, le=5)
    speaker_rating: int = Field(..., ge=1, le=5)
    organization_rating: int = Field(..., ge=1, le=5)
    would_recommend: bool = True
    comments: Optional[str] = None
    highlights: Optional[str] = None
    suggestions: Optional[str] = None
    # Hidden anti-bot honeypot field; legitimate users leave it blank
    website: Optional[str] = Field(default=None, max_length=200)

    @field_validator(
        "overall_rating",
        "content_rating",
        "speaker_rating",
        "organization_rating",
        mode="before",
    )
    @classmethod
    def check_rating_int(cls, value: Any) -> int:
        return _validate_strict_rating(value)

    @field_validator("comments", "highlights", "suggestions")
    @classmethod
    def sanitize_and_cap_text(cls, value: Optional[str]) -> Optional[str]:
        cleaned = strip_control_chars(value)
        if cleaned is None:
            return None
        max_chars = get_settings().PUBLIC_FEEDBACK_TEXT_MAX_CHARS
        if len(cleaned) > max_chars:
            raise ValueError(f"Text field cannot exceed {max_chars} characters.")
        return cleaned


class PublicFeedbackSubmitResponse(BaseModel):
    """Confirmation returned after submitting public feedback."""

    accepted: bool = True
    message: str
