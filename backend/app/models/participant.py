"""Participant ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.feedback import Feedback
    from app.models.workshop import Workshop


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Participant(Base):
    """Registered or attending workshop participant (PII never sent to LLM)."""

    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("workshop_id", "email", name="uq_participant_workshop_email"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workshop_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("workshops.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    year_of_study: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    institution: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(100), default="student", nullable=False)
    registered: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    attended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    workshop: Mapped["Workshop"] = relationship("Workshop", back_populates="participants")
    feedback_entries: Mapped[List["Feedback"]] = relationship(
        "Feedback",
        back_populates="participant",
        passive_deletes=True,
    )
