"""CRUD routes for Workshop Feedback (organizer view & manual entry)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_owned_workshop
from app.models.feedback import Feedback
from app.models.participant import Participant
from app.models.user import User
from app.schemas.feedback import FeedbackCreate, FeedbackResponse, FeedbackUpdate

router = APIRouter(prefix="/workshops/{workshop_id}/feedback", tags=["Feedback"])


def _validate_participant_in_workshop(
    db: Session,
    workshop_id: int,
    participant_id: Optional[int],
) -> None:
    if participant_id is None:
        return
    participant = (
        db.query(Participant)
        .filter(
            Participant.id == participant_id,
            Participant.workshop_id == workshop_id,
        )
        .first()
    )
    if not participant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Participant {participant_id} not found in workshop {workshop_id}.",
        )


def _get_workshop_feedback(
    workshop_id: int,
    feedback_id: int,
    current_user: User,
    db: Session,
) -> Feedback:
    workshop = get_owned_workshop(workshop_id, current_user, db)
    feedback = (
        db.query(Feedback)
        .filter(Feedback.id == feedback_id, Feedback.workshop_id == workshop.id)
        .first()
    )
    if not feedback:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feedback {feedback_id} not found in workshop {workshop_id}.",
        )
    return feedback


@router.get(
    "",
    response_model=List[FeedbackResponse],
    summary="List feedback entries for an owned workshop",
)
def list_feedback(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FeedbackResponse]:
    """Return all feedback entries for an owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    entries = (
        db.query(Feedback)
        .filter(Feedback.workshop_id == workshop.id)
        .order_by(Feedback.submitted_at.desc(), Feedback.id.desc())
        .all()
    )
    return [FeedbackResponse.model_validate(item) for item in entries]


@router.post(
    "",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a manual feedback entry to an owned workshop",
)
def create_feedback(
    workshop_id: int,
    payload: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Create a feedback entry inside an owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    _validate_participant_in_workshop(db, workshop.id, payload.participant_id)

    entry = Feedback(
        workshop_id=workshop.id,
        source="manual",
        **payload.model_dump(),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return FeedbackResponse.model_validate(entry)


@router.get(
    "/{feedback_id}",
    response_model=FeedbackResponse,
    summary="Get a single feedback entry in an owned workshop",
)
def get_feedback(
    workshop_id: int,
    feedback_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Retrieve a single feedback entry."""
    entry = _get_workshop_feedback(workshop_id, feedback_id, current_user, db)
    return FeedbackResponse.model_validate(entry)


@router.put(
    "/{feedback_id}",
    response_model=FeedbackResponse,
    summary="Update a feedback entry in an owned workshop",
)
def update_feedback(
    workshop_id: int,
    feedback_id: int,
    payload: FeedbackUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Update a feedback entry."""
    entry = _get_workshop_feedback(workshop_id, feedback_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)

    if "participant_id" in updates:
        _validate_participant_in_workshop(db, entry.workshop_id, updates["participant_id"])

    for field, value in updates.items():
        setattr(entry, field, value)

    db.commit()
    db.refresh(entry)
    return FeedbackResponse.model_validate(entry)


@router.delete(
    "/{feedback_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a feedback entry from an owned workshop",
)
def delete_feedback(
    workshop_id: int,
    feedback_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a feedback entry."""
    entry = _get_workshop_feedback(workshop_id, feedback_id, current_user, db)
    db.delete(entry)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
