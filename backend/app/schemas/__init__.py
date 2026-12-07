"""Pydantic schemas package and shared field validators."""

from typing import Optional


def clean_optional_text(value: Optional[str]) -> Optional[str]:
    """Strip optional strings and normalize blank values to None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
