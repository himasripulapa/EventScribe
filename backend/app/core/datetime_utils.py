"""UTC datetime normalization helpers for consistent SQLite comparisons."""

from datetime import datetime, timezone


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or offset-aware datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def effective_workshop_end(end_date: datetime) -> datetime:
    """
    Return the effective upper bound for session range checks.

    When end_date is at exact midnight (00:00:00, e.g. from a date-only input
    like '2026-12-15'), treat it as 23:59:59 of that day while keeping stored
    values and API responses unchanged. Explicit non-midnight times keep their
    exact timestamp.
    """
    dt = ensure_utc(end_date)
    if dt.hour == 0 and dt.minute == 0 and dt.second == 0 and dt.microsecond == 0:
        return dt.replace(hour=23, minute=59, second=59)
    return dt
