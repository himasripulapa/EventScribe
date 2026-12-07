"""CRUD routes for organizer-owned Workshops."""

import io
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.datetime_utils import effective_workshop_end, ensure_utc
from app.core.security import get_current_user, get_owned_workshop
from app.models.session import Session as WorkshopSession
from app.models.user import User
from app.models.workshop import Workshop, generate_feedback_token
from app.schemas.workshop import WorkshopCreate, WorkshopResponse, WorkshopUpdate
from app.services.qr_service import build_feedback_qr_png

router = APIRouter(prefix="/workshops", tags=["Workshops"])


@router.get(
    "",
    response_model=List[WorkshopResponse],
    summary="List workshops owned by the authenticated organizer",
)
def list_workshops(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[WorkshopResponse]:
    """Return all workshops owned by the current organizer."""
    workshops = (
        db.query(Workshop)
        .filter(Workshop.owner_id == current_user.id)
        .order_by(Workshop.start_date.desc(), Workshop.id.desc())
        .all()
    )
    return [WorkshopResponse.model_validate(w) for w in workshops]


@router.post(
    "",
    response_model=WorkshopResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workshop",
)
def create_workshop(
    payload: WorkshopCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkshopResponse:
    """Create a workshop owned by the current organizer with an unguessable feedback token."""
    workshop = Workshop(
        owner_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(workshop)
    db.commit()
    db.refresh(workshop)
    return WorkshopResponse.model_validate(workshop)


@router.get(
    "/{workshop_id}",
    response_model=WorkshopResponse,
    summary="Get a single owned workshop",
)
def get_workshop(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkshopResponse:
    """Retrieve details of an owned workshop (returns 404 if missing or unowned)."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    return WorkshopResponse.model_validate(workshop)


@router.put(
    "/{workshop_id}",
    response_model=WorkshopResponse,
    summary="Update an owned workshop",
)
def update_workshop(
    workshop_id: int,
    payload: WorkshopUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkshopResponse:
    """Update workshop metadata while enforcing date ordering and existing session bounds."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)

    effective_start = ensure_utc(updates.get("start_date", workshop.start_date))
    effective_end = ensure_utc(updates.get("end_date", workshop.end_date))
    if effective_end < effective_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_date cannot be before start_date.",
        )

    if "start_date" in updates or "end_date" in updates:
        effective_end_bound = effective_workshop_end(effective_end)
        sessions = (
            db.query(WorkshopSession)
            .filter(WorkshopSession.workshop_id == workshop.id)
            .all()
        )
        for sess in sessions:
            sess_start = ensure_utc(sess.start_time)
            sess_end = ensure_utc(sess.end_time)
            if sess_start < effective_start or sess_end > effective_end_bound:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        f"Cannot update workshop dates: session '{sess.title}' "
                        "would fall outside the new workshop date range."
                    ),
                )

    for field, value in updates.items():
        setattr(workshop, field, value)

    db.commit()
    db.refresh(workshop)
    return WorkshopResponse.model_validate(workshop)


@router.delete(
    "/{workshop_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned workshop",
)
def delete_workshop(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an owned workshop and cascade-delete all associated records."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    db.delete(workshop)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{workshop_id}/feedback-qr",
    summary="Generate a PNG QR code for the workshop's public feedback page",
)
def get_workshop_feedback_qr(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream a PNG QR code pointing to {FRONTEND_BASE_URL}/feedback/{token}."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    settings = get_settings()
    feedback_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/feedback/{workshop.feedback_token}"
    png_bytes = build_feedback_qr_png(feedback_url)
    return StreamingResponse(
        io.BytesIO(png_bytes),
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="workshop_{workshop.id}_feedback_qr.png"'
        },
    )


@router.post(
    "/{workshop_id}/feedback-token/rotate",
    response_model=WorkshopResponse,
    summary="Rotate the workshop's public feedback token",
)
def rotate_feedback_token(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkshopResponse:
    """Generate a new public feedback token and invalidate the previous one."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    workshop.feedback_token = generate_feedback_token()
    db.commit()
    db.refresh(workshop)
    return WorkshopResponse.model_validate(workshop)
