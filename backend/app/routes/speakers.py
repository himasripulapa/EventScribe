"""CRUD routes for Workshop Speakers."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_owned_workshop
from app.models.speaker import Speaker
from app.models.user import User
from app.schemas.speaker import SpeakerCreate, SpeakerResponse, SpeakerUpdate

router = APIRouter(prefix="/workshops/{workshop_id}/speakers", tags=["Speakers"])


def _get_workshop_speaker(
    workshop_id: int,
    speaker_id: int,
    current_user: User,
    db: Session,
) -> Speaker:
    """Verify workshop ownership and return speaker scoped to that workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    speaker = (
        db.query(Speaker)
        .filter(Speaker.id == speaker_id, Speaker.workshop_id == workshop.id)
        .first()
    )
    if not speaker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Speaker {speaker_id} not found in workshop {workshop_id}.",
        )
    return speaker


@router.get(
    "",
    response_model=List[SpeakerResponse],
    summary="List speakers for an owned workshop",
)
def list_speakers(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SpeakerResponse]:
    """Return all speakers belonging to the specified owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    speakers = (
        db.query(Speaker)
        .filter(Speaker.workshop_id == workshop.id)
        .order_by(Speaker.id.asc())
        .all()
    )
    return [SpeakerResponse.model_validate(s) for s in speakers]


@router.post(
    "",
    response_model=SpeakerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a speaker to an owned workshop",
)
def create_speaker(
    workshop_id: int,
    payload: SpeakerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    """Create a speaker inside an owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    speaker = Speaker(
        workshop_id=workshop.id,
        **payload.model_dump(),
    )
    db.add(speaker)
    db.commit()
    db.refresh(speaker)
    return SpeakerResponse.model_validate(speaker)


@router.get(
    "/{speaker_id}",
    response_model=SpeakerResponse,
    summary="Get a single speaker in an owned workshop",
)
def get_speaker(
    workshop_id: int,
    speaker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    """Retrieve a speaker from an owned workshop."""
    speaker = _get_workshop_speaker(workshop_id, speaker_id, current_user, db)
    return SpeakerResponse.model_validate(speaker)


@router.put(
    "/{speaker_id}",
    response_model=SpeakerResponse,
    summary="Update a speaker in an owned workshop",
)
def update_speaker(
    workshop_id: int,
    speaker_id: int,
    payload: SpeakerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    """Update a speaker's details."""
    speaker = _get_workshop_speaker(workshop_id, speaker_id, current_user, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(speaker, field, value)

    db.commit()
    db.refresh(speaker)
    return SpeakerResponse.model_validate(speaker)


@router.delete(
    "/{speaker_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a speaker from an owned workshop",
)
def delete_speaker(
    workshop_id: int,
    speaker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a speaker (any linked sessions keep running with speaker_id set to null)."""
    speaker = _get_workshop_speaker(workshop_id, speaker_id, current_user, db)
    db.delete(speaker)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
