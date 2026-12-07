"""Workshop ORM model."""

from datetime import datetime, timezone
import secrets
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.document import UploadedDocument
    from app.models.feedback import Feedback
    from app.models.participant import Participant
    from app.models.report import Report
    from app.models.session import Session
    from app.models.speaker import Speaker
    from app.models.user import User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_feedback_token() -> str:
    """Generate an unguessable URL-safe public feedback token."""
    return secrets.token_urlsafe(24)


class Workshop(Base):
    """Workshop or academic/institutional event owned by an organizer."""

    __tablename__ = "workshops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subtitle: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    objectives: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    organizer_department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    institution_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    venue: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mode: Mapped[str] = mapped_column(String(50), default="in-person", nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    target_audience: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    feedback_token: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        default=generate_feedback_token,
    )
    feedback_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    owner: Mapped["User"] = relationship("User", back_populates="workshops")
    speakers: Mapped[List["Speaker"]] = relationship(
        "Speaker",
        back_populates="workshop",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    sessions: Mapped[List["Session"]] = relationship(
        "Session",
        back_populates="workshop",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    participants: Mapped[List["Participant"]] = relationship(
        "Participant",
        back_populates="workshop",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    feedback_entries: Mapped[List["Feedback"]] = relationship(
        "Feedback",
        back_populates="workshop",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    documents: Mapped[List["UploadedDocument"]] = relationship(
        "UploadedDocument",
        back_populates="workshop",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    reports: Mapped[List["Report"]] = relationship(
        "Report",
        back_populates="workshop",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
