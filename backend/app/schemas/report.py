"""Pydantic schemas for versioned Workshop Reports."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas import clean_optional_text

ReportStatus = Literal["draft", "reviewed", "final"]


class SpeakerBioItem(BaseModel):
    """Polished speaker bio entry stored inside Report.sections."""

    speaker_id: int
    name: str
    polished_bio: str


class ReportSectionsUpdate(BaseModel):
    """Partial or full section edits submitted by the organizer."""

    executive_summary: Optional[str] = None
    background_and_objectives: Optional[str] = None
    key_outcomes: Optional[str] = None
    feedback_themes: Optional[str] = None
    recommendations: Optional[str] = None
    conclusion: Optional[str] = None
    speaker_bios: Optional[List[SpeakerBioItem]] = None


class ReportGenerateRequest(BaseModel):
    """Optional overrides when generating a new workshop report version."""

    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    signatory_name: Optional[str] = Field(default=None, max_length=255)
    signatory_title: Optional[str] = Field(default=None, max_length=255)

    @field_validator("title", "signatory_name", "signatory_title")
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class ReportUpdateRequest(BaseModel):
    """Payload for organizer editing of report metadata, status, and sections."""

    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    status: Optional[ReportStatus] = None
    sections: Optional[ReportSectionsUpdate] = None
    signatory_name: Optional[str] = Field(default=None, max_length=255)
    signatory_title: Optional[str] = Field(default=None, max_length=255)

    @field_validator("title", "signatory_name", "signatory_title")
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class ReportSectionRegenerateRequest(BaseModel):
    """Options when regenerating a single narrative section."""

    refresh_stats: bool = False
    instruction: Optional[str] = Field(default=None, max_length=500)

    @field_validator("instruction")
    @classmethod
    def clean_instruction(cls, value: Optional[str]) -> Optional[str]:
        return clean_optional_text(value)


class ReportResponse(BaseModel):
    """Serialized workshop report version."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    version: int
    title: str
    status: str
    sections: Dict[str, Any]
    stats_snapshot: Dict[str, Any]
    ai_model_used: Optional[str] = None
    signatory_name: Optional[str] = None
    signatory_title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
