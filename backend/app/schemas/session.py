"""Pydantic schemas for Schedule Session CRUD."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.datetime_utils import ensure_utc
from app.schemas import clean_optional_text

SessionType = Literal["keynote", "talk", "hands-on", "panel", "break", "other"]


class SessionCreate(BaseModel):
    """Payload to create a workshop schedule session."""

    speaker_id: Optional[int] = Field(default=None, gt=0)
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    session_type: SessionType = "talk"
    start_time: datetime
    end_time: datetime
    location: Optional[str] = Field(default=None, max_length=255)
    sort_order: int = Field(default=0, ge=0)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Session title must be at least 2 characters.")
        return cleaned

    @field_validator("description", "location")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def validate_times(self) -> "SessionCreate":
        self.start_time = ensure_utc(self.start_time)
        self.end_time = ensure_utc(self.end_time)
        if self.end_time <= self.start_time:
            raise ValueError("Session end_time must be after start_time.")
        return self


class SessionUpdate(BaseModel):
    """Payload to update an existing schedule session."""

    speaker_id: Optional[int] = Field(default=None, gt=0)
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = None
    session_type: Optional[SessionType] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    location: Optional[str] = Field(default=None, max_length=255)
    sort_order: Optional[int] = Field(default=None, ge=0)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Session title must be at least 2 characters.")
        return cleaned

    @field_validator("description", "location")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def validate_times(self) -> "SessionUpdate":
        if self.start_time is not None:
            self.start_time = ensure_utc(self.start_time)
        if self.end_time is not None:
            self.end_time = ensure_utc(self.end_time)
        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time <= self.start_time
        ):
            raise ValueError("Session end_time must be after start_time.")
        return self


class SessionResponse(BaseModel):
    """Serialized schedule session representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    speaker_id: Optional[int] = None
    speaker_name: Optional[str] = None
    title: str
    description: Optional[str] = None
    session_type: str
    start_time: datetime
    end_time: datetime
    location: Optional[str] = None
    sort_order: int
