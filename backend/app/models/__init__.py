"""ORM models package; importing this registers all tables on Base.metadata."""

from app.models.document import UploadedDocument
from app.models.feedback import Feedback
from app.models.participant import Participant
from app.models.report import Report
from app.models.session import Session
from app.models.speaker import Speaker
from app.models.user import User
from app.models.workshop import Workshop

__all__ = [
    "User",
    "Workshop",
    "Speaker",
    "Session",
    "Participant",
    "Feedback",
    "UploadedDocument",
    "Report",
]
