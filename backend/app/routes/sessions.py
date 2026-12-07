"""CRUD routes for Workshop Schedule Sessions."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.datetime_utils import effective_workshop_end, ensure_utc
from app.core.security import get_current_user, get_owned_workshop
from app.models.session import Session as WorkshopSession
from app.models.speaker import Speaker
from app.models.user import User
from app.models.workshop import Workshop
from app.schemas.session import SessionCreate, SessionResponse, SessionUpdate

router = APIRouter(prefix="/workshops/{workshop_id}/sessions", tags=["Sessions"])


def _validate_session_constraints(
    workshop: Workshop,
    start_time: datetime,
    end_time: datetime,
    speaker_id: Optional[int],
    db: Session,
) -> None:
    """Validate session time bounds against workshop dates and speaker ownership."""
    s_start = ensure_utc(start_time)
    s_end = ensure_utc(end_time)
    w_start = ensure_utc(workshop.start_date)
    w_end = effective_workshop_end(workshop.end_date)

    if s_end <= s_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Session end_time must be after start_time.",
        )

    if s_start < w_start or s_end > w_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Session start_time and end_time must fall within the workshop date range "
                f"({w_start.isoformat()} to {w_end.isoformat()})."
            ),
        )

    if speaker_id is not None:
        speaker = (
            db.query(Speaker)
            .filter(Speaker.id == speaker_id, Speaker.workshop_id == workshop.id)
            .first()
        )
        if not speaker:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Speaker {speaker_id} not found in workshop {workshop.id}.",
            )


def _get_workshop_session(
    workshop_id: int,
    session_id: int,
    current_user: User,
    db: Session,
) -> tuple[Workshop, WorkshopSession]:
    """Verify workshop ownership and return session scoped to that workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    session_obj = (
        db.query(WorkshopSession)
        .options(joinedload(WorkshopSession.speaker))
        .filter(
            WorkshopSession.id == session_id,
            WorkshopSession.workshop_id == workshop.id,
        )
        .first()
    )
    if not session_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found in workshop {workshop_id}.",
        )
    return workshop, session_obj


@router.get(
    "",
    response_model=List[SessionResponse],
    summary="List schedule sessions for an owned workshop",
)
def list_sessions(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SessionResponse]:
    """Return ordered schedule sessions for the specified owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    sessions = (
        db.query(WorkshopSession)
        .options(joinedload(WorkshopSession.speaker))
        .filter(WorkshopSession.workshop_id == workshop.id)
        .order_by(
            WorkshopSession.sort_order.asc(),
            WorkshopSession.start_time.asc(),
            WorkshopSession.id.asc(),
        )
        .all()
    )
    return [SessionResponse.model_validate(s) for s in sessions]


@router.post(
    "",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a schedule session in an owned workshop",
)
def create_session(
    workshop_id: int,
    payload: SessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Create a session after validating time range and optional speaker link."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    _validate_session_constraints(
        workshop=workshop,
        start_time=payload.start_time,
        end_time=payload.end_time,
        speaker_id=payload.speaker_id,
        db=db,
    )

    session_obj = WorkshopSession(
        workshop_id=workshop.id,
        **payload.model_dump(),
    )
    db.add(session_obj)
    db.commit()

    created = (
        db.query(WorkshopSession)
        .options(joinedload(WorkshopSession.speaker))
        .filter(WorkshopSession.id == session_obj.id)
        .first()
    )
    return SessionResponse.model_validate(created)


@router.get(
    "/{session_id}",
    response_model=SessionResponse,
    summary="Get a single session in an owned workshop",
)
def get_session(
    workshop_id: int,
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Retrieve a single schedule session."""
    _, session_obj = _get_workshop_session(workshop_id, session_id, current_user, db)
    return SessionResponse.model_validate(session_obj)


@router.put(
    "/{session_id}",
    response_model=SessionResponse,
    summary="Update a session in an owned workshop",
)
def update_session(
    workshop_id: int,
    session_id: int,
    payload: SessionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Update a schedule session and validate merged times and speaker link."""
    workshop, session_obj = _get_workshop_session(
        workshop_id, session_id, current_user, db
    )
    updates = payload.model_dump(exclude_unset=True)

    effective_start = updates.get("start_time", session_obj.start_time)
    effective_end = updates.get("end_time", session_obj.end_time)
    effective_speaker_id = (
        updates["speaker_id"] if "speaker_id" in updates else session_obj.speaker_id
    )

    _validate_session_constraints(
        workshop=workshop,
        start_time=effective_start,
        end_time=effective_end,
        speaker_id=effective_speaker_id,
        db=db,
    )

    for field, value in updates.items():
        setattr(session_obj, field, value)

    db.commit()
    updated = (
        db.query(WorkshopSession)
        .options(joinedload(WorkshopSession.speaker))
        .filter(WorkshopSession.id == session_obj.id)
        .first()
    )
    return SessionResponse.model_validate(updated)


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a session from an owned workshop",
)
def delete_session(
    workshop_id: int,
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a schedule session."""
    _, session_obj = _get_workshop_session(workshop_id, session_id, current_user, db)
    db.delete(session_obj)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
