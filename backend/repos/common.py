"""Small helpers shared by the repositories."""
import re
from datetime import date, datetime, timedelta, timezone

from backend.errors import invalid


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def utc_today():
    return datetime.now(timezone.utc).date().isoformat()


def shift(day_iso, days):
    return (date.fromisoformat(day_iso) + timedelta(days=days)).isoformat()


def date_param(name, value, default=None):
    """Validate a YYYY-MM-DD query parameter."""
    if value is None:
        return default
    try:
        if len(value) != 10:
            raise ValueError
        date.fromisoformat(value)
    except ValueError:
        raise invalid(name, "Enter a valid date (YYYY-MM-DD).") from None
    return value


_FORBIDDEN_TEXT = re.compile("[\x00\ud800-\udfff]")


def has_forbidden_characters(value):
    """PostgreSQL cannot store NUL characters or lone surrogates, so we refuse them up front."""
    return _FORBIDDEN_TEXT.search(value) is not None


def text_param(name, value):
    """Validate free text from a query parameter."""
    if value is not None and has_forbidden_characters(value):
        raise invalid(name, "Contains characters that are not allowed.")
    return value
