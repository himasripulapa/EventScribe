"""Pydantic schemas for Workshop CRUD."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.datetime_utils import ensure_utc
from app.schemas import clean_optional_text

WorkshopMode = Literal["in-person", "online", "hybrid"]


class WorkshopCreate(BaseModel):
    """Payload to create a new workshop."""

    title: str = Field(..., min_length=2, max_length=255)
    subtitle: Optional[str] = Field(default=None, max_length=500)
    description: Optional[str] = None
    objectives: Optional[str] = None
    category: Optional[str] = Field(default=None, max_length=120)
    organizer_department: Optional[str] = Field(default=None, max_length=255)
    institution_name: Optional[str] = Field(default=None, max_length=255)
    venue: Optional[str] = Field(default=None, max_length=255)
    mode: WorkshopMode = "in-person"
    start_date: datetime
    end_date: datetime
    target_audience: Optional[str] = Field(default=None, max_length=255)
    feedback_enabled: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Title must be at least 2 characters.")
        return cleaned

    @field_validator(
        "subtitle",
        "description",
        "objectives",
        "category",
        "organizer_department",
        "institution_name",
        "venue",
        "target_audience",
    )
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def validate_dates(self) -> "WorkshopCreate":
        self.start_date = ensure_utc(self.start_date)
        self.end_date = ensure_utc(self.end_date)
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        return self


class WorkshopUpdate(BaseModel):
    """Payload to update an existing workshop (supports partial updates)."""

    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    subtitle: Optional[str] = Field(default=None, max_length=500)
    description: Optional[str] = None
    objectives: Optional[str] = None
    category: Optional[str] = Field(default=None, max_length=120)
    organizer_department: Optional[str] = Field(default=None, max_length=255)
    institution_name: Optional[str] = Field(default=None, max_length=255)
    venue: Optional[str] = Field(default=None, max_length=255)
    mode: Optional[WorkshopMode] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    target_audience: Optional[str] = Field(default=None, max_length=255)
    feedback_enabled: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Title must be at least 2 characters.")
        return cleaned

    @field_validator(
        "subtitle",
        "description",
        "objectives",
        "category",
        "organizer_department",
        "institution_name",
        "venue",
        "target_audience",
    )
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def validate_dates(self) -> "WorkshopUpdate":
        if self.start_date is not None:
            self.start_date = ensure_utc(self.start_date)
        if self.end_date is not None:
            self.end_date = ensure_utc(self.end_date)
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("end_date cannot be before start_date.")
        return self


class WorkshopResponse(BaseModel):
    """Serialized workshop representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    title: str
    subtitle: Optional[str] = None
    description: Optional[str] = None
    objectives: Optional[str] = None
    category: Optional[str] = None
    organizer_department: Optional[str] = None
    institution_name: Optional[str] = None
    venue: Optional[str] = None
    mode: str
    start_date: datetime
    end_date: datetime
    target_audience: Optional[str] = None
    feedback_token: str
    feedback_enabled: bool
    created_at: datetime
    updated_at: datetime
