"""Text sanitization helpers (formula injection neutralization, control character stripping)."""

import re
from typing import Optional

FORMULA_PREFIXES = ("=", "+", "-", "@")
# Strip ASCII control characters except tab (\x09), newline (\x0a), carriage return (\x0d)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def strip_control_chars(value: Optional[str]) -> Optional[str]:
    """Remove non-printable control characters while preserving normal whitespace/newlines."""
    if value is None:
        return None
    cleaned = _CONTROL_CHAR_RE.sub("", value).strip()
    return cleaned or None


def neutralize_formula_injection(value: Optional[str]) -> Optional[str]:
    """
    Neutralize potential spreadsheet formula injection in text cells.

    If a cell's leading non-whitespace character is '=', '+', '-', or '@',
    prefix with a single quote before storing.
    """
    if value is None:
        return None
    if value.lstrip().startswith(FORMULA_PREFIXES):
        return "'" + value
    return value
