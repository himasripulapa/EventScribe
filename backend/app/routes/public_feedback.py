"""Unauthenticated public feedback routes with rate limiting, honeypot, and duplicate protection."""

import hashlib
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import build_rate_limit_dependency, get_client_ip
from app.core.text_utils import neutralize_formula_injection
from app.models.feedback import Feedback
from app.models.workshop import Workshop
from app.schemas.public_feedback import (
    PublicFeedbackSubmitRequest,
    PublicFeedbackSubmitResponse,
    PublicWorkshopInfoResponse,
)

router = APIRouter(prefix="/public/feedback", tags=["Public Feedback"])

public_feedback_rate_limit = build_rate_limit_dependency(
    scope="public_feedback",
    max_requests_attr="RATE_LIMIT_PUBLIC_FEEDBACK_MAX",
    window_seconds_attr="RATE_LIMIT_PUBLIC_FEEDBACK_WINDOW_SECONDS",
)


def _get_active_feedback_workshop(token: str, db: Session) -> Workshop:
    """Return workshop for a valid, feedback-enabled token or generic 404."""
    workshop = (
        db.query(Workshop)
        .filter(
            Workshop.feedback_token == token,
            Workshop.feedback_enabled.is_(True),
        )
        .first()
    )
    if not workshop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback form not found.",
        )
    return workshop


def _compute_submission_hash(token: str, request: Request) -> str:
    """
    Compute a salted HMAC-SHA256 fingerprint from token, X-Forwarded-For IP, and User-Agent.

    Raw IP addresses and User-Agent strings are never persisted.
    """
    settings = get_settings()
    client_ip = get_client_ip(request)
    user_agent = (request.headers.get("user-agent") or "").strip()
    message = f"{token}|{client_ip}|{user_agent}".encode("utf-8")
    key = settings.effective_feedback_hash_salt.encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


@router.get(
    "/{token}",
    response_model=PublicWorkshopInfoResponse,
    summary="Fetch non-sensitive workshop metadata for a public feedback link",
)
def get_public_feedback_workshop(
    token: str,
    db: Session = Depends(get_db),
) -> PublicWorkshopInfoResponse:
    """Return non-sensitive workshop details for participants; 404 if unknown or disabled."""
    workshop = _get_active_feedback_workshop(token, db)
    return PublicWorkshopInfoResponse.model_validate(workshop)


@router.post(
    "/{token}",
    response_model=PublicFeedbackSubmitResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(public_feedback_rate_limit)],
    summary="Submit anonymous participant feedback via public link",
)
def submit_public_feedback(
    token: str,
    payload: PublicFeedbackSubmitRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicFeedbackSubmitResponse:
    """Validate and record participant feedback with honeypot, rate limit, and duplicate protection."""
    workshop = _get_active_feedback_workshop(token, db)

    # Honeypot check: silently accept bot submissions without persisting
    if payload.website and payload.website.strip():
        return PublicFeedbackSubmitResponse(
            accepted=True,
            message="Thank you for your feedback.",
        )

    settings = get_settings()
    submission_hash = _compute_submission_hash(token, request)
    existing_count = (
        db.query(Feedback)
        .filter(
            Feedback.workshop_id == workshop.id,
            Feedback.submission_hash == submission_hash,
        )
        .count()
    )
    if existing_count >= settings.PUBLIC_FEEDBACK_MAX_PER_HASH:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Duplicate submission limit reached for this workshop.",
        )

    entry = Feedback(
        workshop_id=workshop.id,
        participant_id=None,
        overall_rating=payload.overall_rating,
        content_rating=payload.content_rating,
        speaker_rating=payload.speaker_rating,
        organization_rating=payload.organization_rating,
        would_recommend=payload.would_recommend,
        comments=neutralize_formula_injection(payload.comments),
        highlights=neutralize_formula_injection(payload.highlights),
        suggestions=neutralize_formula_injection(payload.suggestions),
        source="public_link",
        submission_hash=submission_hash,
    )
    db.add(entry)
    db.commit()

    return PublicFeedbackSubmitResponse(
        accepted=True,
        message="Thank you for your feedback.",
    )
