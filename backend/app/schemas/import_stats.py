"""Schemas for CSV/Excel import preview/results and Workshop statistics."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel

ImportEntityType = Literal["participants", "feedback", "speakers", "sessions"]
TemplateFormat = Literal["csv", "xlsx"]


class ImportRowError(BaseModel):
    """Row-level validation error reported during preview or import."""

    row: int
    field: Optional[str] = None
    message: str


class ImportPreviewResponse(BaseModel):
    """Validation summary returned without persisting anything to the database."""

    entity_type: ImportEntityType
    filename: str
    total_rows: int
    valid_count: int
    error_count: int
    valid_rows: List[Dict[str, Any]]
    errors: List[ImportRowError]


class ImportResultResponse(BaseModel):
    """Result summary returned after committing an import."""

    entity_type: ImportEntityType
    filename: str
    total_rows: int
    imported_count: int
    skipped_count: int
    errors: List[ImportRowError]


class BreakdownItem(BaseModel):
    """Aggregated registration and attendance breakdown for a single category value."""

    label: str
    registered: int
    attended: int
    attendance_rate: float


class CategoryRatingAverages(BaseModel):
    """Average ratings across the four feedback categories."""

    overall: float
    content: float
    speaker: float
    organization: float
    combined_average: float


class RatingDistribution(BaseModel):
    """1-to-5 rating counts per feedback category."""

    overall: Dict[str, int]
    content: Dict[str, int]
    speaker: Dict[str, int]
    organization: Dict[str, int]


class WorkshopStatsResponse(BaseModel):
    """All Python-computed participation and feedback statistics for a workshop."""

    workshop_id: int
    total_participants: int
    registered_count: int
    attended_count: int
    attendance_rate: float
    breakdown_by_department: List[BreakdownItem]
    breakdown_by_year: List[BreakdownItem]
    breakdown_by_institution: List[BreakdownItem]
    breakdown_by_role: List[BreakdownItem]
    feedback_count: int
    feedback_comment_count: int
    would_recommend_count: int
    recommendation_rate: float
    average_ratings: CategoryRatingAverages
    rating_distribution: RatingDistribution
