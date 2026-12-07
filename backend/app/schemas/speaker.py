"""Pydantic schemas for Speaker CRUD."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas import clean_optional_text


class SpeakerCreate(BaseModel):
    """Payload to add a speaker to a workshop."""

    name: str = Field(..., min_length=2, max_length=255)
    title: Optional[str] = Field(default=None, max_length=255)
    organization: Optional[str] = Field(default=None, max_length=255)
    email: Optional[EmailStr] = None
    bio: Optional[str] = None
    expertise: Optional[str] = Field(default=None, max_length=500)
    photo_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Speaker name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("title", "organization", "bio", "expertise", "photo_url")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class SpeakerUpdate(BaseModel):
    """Payload to update an existing speaker."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    title: Optional[str] = Field(default=None, max_length=255)
    organization: Optional[str] = Field(default=None, max_length=255)
    email: Optional[EmailStr] = None
    bio: Optional[str] = None
    expertise: Optional[str] = Field(default=None, max_length=500)
    photo_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Speaker name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("title", "organization", "bio", "expertise", "photo_url")
    @classmethod
    def clean_optionals(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class SpeakerResponse(BaseModel):
    """Serialized speaker representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    name: str
    title: Optional[str] = None
    organization: Optional[str] = None
    email: Optional[str] = None
    bio: Optional[str] = None
    expertise: Optional[str] = None
    photo_url: Optional[str] = None
    created_at: datetime
