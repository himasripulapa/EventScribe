"""Pydantic schemas for Feedback CRUD."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas import clean_optional_text


def _validate_strict_rating(value: Any) -> Any:
    """Ensure ratings are strict integers between 1 and 5 (reject floats and booleans)."""
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("Rating must be an integer between 1 and 5.")
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped.isdigit():
            raise ValueError("Rating must be an integer between 1 and 5.")
        value = int(stripped)
    if not isinstance(value, int) or value < 1 or value > 5:
        raise ValueError("Rating must be an integer between 1 and 5.")
    return value


class FeedbackCreate(BaseModel):
    """Payload to create a feedback entry (organizer manual entry)."""

    participant_id: Optional[int] = Field(default=None, gt=0)
    overall_rating: int = Field(..., ge=1, le=5)
    content_rating: int = Field(..., ge=1, le=5)
    speaker_rating: int = Field(..., ge=1, le=5)
    organization_rating: int = Field(..., ge=1, le=5)
    would_recommend: bool = True
    comments: Optional[str] = None
    highlights: Optional[str] = None
    suggestions: Optional[str] = None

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
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class FeedbackUpdate(BaseModel):
    """Payload to update an existing feedback entry."""

    participant_id: Optional[int] = Field(default=None, gt=0)
    overall_rating: Optional[int] = Field(default=None, ge=1, le=5)
    content_rating: Optional[int] = Field(default=None, ge=1, le=5)
    speaker_rating: Optional[int] = Field(default=None, ge=1, le=5)
    organization_rating: Optional[int] = Field(default=None, ge=1, le=5)
    would_recommend: Optional[bool] = None
    comments: Optional[str] = None
    highlights: Optional[str] = None
    suggestions: Optional[str] = None

    @field_validator(
        "overall_rating",
        "content_rating",
        "speaker_rating",
        "organization_rating",
        mode="before",
    )
    @classmethod
    def check_rating_int(cls, value: Any) -> Optional[int]:
        if value is None:
            return None
        return _validate_strict_rating(value)

    @field_validator("comments", "highlights", "suggestions")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class FeedbackResponse(BaseModel):
    """Serialized feedback entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    participant_id: Optional[int] = None
    overall_rating: int
    content_rating: int
    speaker_rating: int
    organization_rating: int
    would_recommend: bool
    comments: Optional[str] = None
    highlights: Optional[str] = None
    suggestions: Optional[str] = None
    source: str
    submitted_at: datetime
