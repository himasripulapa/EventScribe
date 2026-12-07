"""Route for Python-computed workshop participation and feedback statistics."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_owned_workshop
from app.models.user import User
from app.schemas.import_stats import WorkshopStatsResponse
from app.services.stats_service import compute_workshop_stats

router = APIRouter(prefix="/workshops/{workshop_id}/stats", tags=["Statistics"])


@router.get(
    "",
    response_model=WorkshopStatsResponse,
    summary="Get computed participation and feedback statistics for a workshop",
)
def get_workshop_stats(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkshopStatsResponse:
    """Compute and return all attendance breakdowns and feedback rating metrics."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    return compute_workshop_stats(workshop.id, db)
