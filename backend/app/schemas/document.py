"""Pydantic schemas for UploadedDocument CRUD."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.text_utils import strip_control_chars


class UploadedDocumentUpdate(BaseModel):
    """Payload to rename or adjust extracted text of an uploaded document."""

    original_filename: Optional[str] = Field(default=None, min_length=1, max_length=255)
    extracted_text: Optional[str] = Field(default=None, min_length=1)

    @field_validator("original_filename")
    @classmethod
    def clean_filename(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Filename cannot be empty.")
        return cleaned

    @field_validator("extracted_text")
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = strip_control_chars(value)
        if not cleaned:
            raise ValueError("extracted_text cannot be empty.")
        return cleaned


class UploadedDocumentResponse(BaseModel):
    """Serialized uploaded document with extracted text."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    original_filename: str
    content_type: str
    file_size_bytes: int
    extracted_text: str
    char_count: int
    uploaded_at: datetime
