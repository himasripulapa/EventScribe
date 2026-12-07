"""Feedback ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.participant import Participant
    from app.models.workshop import Workshop


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Feedback(Base):
    """Workshop evaluation ratings and anonymized comments."""

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workshop_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("workshops.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    participant_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("participants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    overall_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    content_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    organization_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    would_recommend: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    highlights: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    suggestions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)
    submission_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    workshop: Mapped["Workshop"] = relationship("Workshop", back_populates="feedback_entries")
    participant: Mapped[Optional["Participant"]] = relationship(
        "Participant",
        back_populates="feedback_entries",
    )
