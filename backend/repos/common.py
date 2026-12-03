"""Small helpers shared by the repositories."""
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
