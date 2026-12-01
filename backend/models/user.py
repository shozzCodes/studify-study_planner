"""User model and the validation rules for usernames and passwords (SRS 3.1)."""
import re
from dataclasses import dataclass

from backend.models.task import ValidationError

USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{3,30}")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


@dataclass(frozen=True)
class User:
    id: int
    username: str


def validate_username(username):
    """3 to 30 letters, digits or underscores. Returns the username unchanged."""
    if not isinstance(username, str) or USERNAME_PATTERN.fullmatch(username) is None:
        raise ValidationError("username", "must be 3 to 30 letters, digits or underscores")
    return username


def validate_password(password):
    """8 to 128 characters that can be encoded as UTF-8. Returns the password unchanged."""
    if not isinstance(password, str):
        raise ValidationError("password", "must be text")
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValidationError(
            "password", f"must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters")
    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise ValidationError("password", "contains invalid characters") from None
    return password