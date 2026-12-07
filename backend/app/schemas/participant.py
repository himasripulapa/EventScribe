"""Pydantic schemas for Participant CRUD."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas import clean_optional_text

ParticipantRole = Literal["student", "faculty", "researcher", "industry", "other"]


class ParticipantCreate(BaseModel):
    """Payload to add a participant to a workshop."""

    full_name: str = Field(..., min_length=2, max_length=255)
    email: Optional[EmailStr] = None
    department: Optional[str] = Field(default=None, max_length=255)
    year_of_study: Optional[str] = Field(default=None, max_length=100)
    institution: Optional[str] = Field(default=None, max_length=255)
    role: ParticipantRole = "student"
    registered: bool = True
    attended: bool = False

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Participant full_name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("department", "year_of_study", "institution")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class ParticipantUpdate(BaseModel):
    """Payload to update an existing participant."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    email: Optional[EmailStr] = None
    department: Optional[str] = Field(default=None, max_length=255)
    year_of_study: Optional[str] = Field(default=None, max_length=100)
    institution: Optional[str] = Field(default=None, max_length=255)
    role: Optional[ParticipantRole] = None
    registered: Optional[bool] = None
    attended: Optional[bool] = None

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Participant full_name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("department", "year_of_study", "institution")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class ParticipantResponse(BaseModel):
    """Serialized participant representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    full_name: str
    email: Optional[str] = None
    department: Optional[str] = None
    year_of_study: Optional[str] = None
    institution: Optional[str] = None
    role: str
    registered: bool
    attended: bool
    created_at: datetime
