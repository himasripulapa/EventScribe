"""Report ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.workshop import Workshop


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Report(Base):
    """Generated versioned workshop report with editable narrative sections and stats snapshot."""

    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("workshop_id", "version", name="uq_report_workshop_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workshop_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("workshops.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="draft", nullable=False)
    sections: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    stats_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    ai_model_used: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    signatory_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    signatory_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    workshop: Mapped["Workshop"] = relationship("Workshop", back_populates="reports")
