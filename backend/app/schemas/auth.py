"""Authentication and user profile schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.config import get_settings


class UserRegisterRequest(BaseModel):
    """Payload to register a new workshop organizer."""

    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    organization: Optional[str] = Field(default=None, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("organization")
    @classmethod
    def clean_organization(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        min_len = get_settings().MIN_PASSWORD_LENGTH
        if len(value) < min_len:
            raise ValueError(f"Password must be at least {min_len} characters long.")
        if not value.strip():
            raise ValueError("Password cannot be purely whitespace.")
        return value


class UserLoginRequest(BaseModel):
    """Payload to log in an organizer."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    """Public organizer profile returned by auth endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    organization: Optional[str] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token response returned on register/login."""

    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse
