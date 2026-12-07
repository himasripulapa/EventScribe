"""CRUD routes for Workshop Participants."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_owned_workshop
from app.models.participant import Participant
from app.models.user import User
from app.schemas.participant import (
    ParticipantCreate,
    ParticipantResponse,
    ParticipantUpdate,
)

router = APIRouter(prefix="/workshops/{workshop_id}/participants", tags=["Participants"])


def _get_workshop_participant(
    workshop_id: int,
    participant_id: int,
    current_user: User,
    db: Session,
) -> Participant:
    """Verify workshop ownership and return participant scoped to that workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    participant = (
        db.query(Participant)
        .filter(
            Participant.id == participant_id,
            Participant.workshop_id == workshop.id,
        )
        .first()
    )
    if not participant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Participant {participant_id} not found in workshop {workshop_id}.",
        )
    return participant


def _ensure_unique_participant_email(
    db: Session,
    workshop_id: int,
    email: str | None,
    exclude_participant_id: int | None = None,
) -> None:
    """Reject duplicate participant email within the same workshop."""
    if not email:
        return
    query = db.query(Participant).filter(
        Participant.workshop_id == workshop_id,
        Participant.email == email,
    )
    if exclude_participant_id is not None:
        query = query.filter(Participant.id != exclude_participant_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Participant with email '{email}' already exists in this workshop.",
        )


@router.get(
    "",
    response_model=List[ParticipantResponse],
    summary="List participants for an owned workshop",
)
def list_participants(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ParticipantResponse]:
    """Return all participants in the owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    participants = (
        db.query(Participant)
        .filter(Participant.workshop_id == workshop.id)
        .order_by(Participant.id.asc())
        .all()
    )
    return [ParticipantResponse.model_validate(p) for p in participants]


@router.post(
    "",
    response_model=ParticipantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a participant to an owned workshop",
)
def create_participant(
    workshop_id: int,
    payload: ParticipantCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ParticipantResponse:
    """Create a participant while enforcing per-workshop email uniqueness."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    _ensure_unique_participant_email(db, workshop.id, payload.email)

    participant = Participant(
        workshop_id=workshop.id,
        **payload.model_dump(),
    )
    db.add(participant)
    db.commit()
    db.refresh(participant)
    return ParticipantResponse.model_validate(participant)


@router.get(
    "/{participant_id}",
    response_model=ParticipantResponse,
    summary="Get a single participant in an owned workshop",
)
def get_participant(
    workshop_id: int,
    participant_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ParticipantResponse:
    """Retrieve a participant from an owned workshop."""
    participant = _get_workshop_participant(workshop_id, participant_id, current_user, db)
    return ParticipantResponse.model_validate(participant)


@router.put(
    "/{participant_id}",
    response_model=ParticipantResponse,
    summary="Update a participant in an owned workshop",
)
def update_participant(
    workshop_id: int,
    participant_id: int,
    payload: ParticipantUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ParticipantResponse:
    """Update participant details with per-workshop email uniqueness enforcement."""
    participant = _get_workshop_participant(workshop_id, participant_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates:
        _ensure_unique_participant_email(
            db,
            participant.workshop_id,
            updates["email"],
            exclude_participant_id=participant.id,
        )

    for field, value in updates.items():
        setattr(participant, field, value)

    db.commit()
    db.refresh(participant)
    return ParticipantResponse.model_validate(participant)


@router.delete(
    "/{participant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a participant from an owned workshop",
)
def delete_participant(
    workshop_id: int,
    participant_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a participant (linked feedback rows keep existing with participant_id=null)."""
    participant = _get_workshop_participant(workshop_id, participant_id, current_user, db)
    db.delete(participant)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
