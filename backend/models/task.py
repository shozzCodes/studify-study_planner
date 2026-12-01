"""Task model: one unit of study work, validated on creation and on update."""
import math
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Optional

VALID_STATUSES = ("pending", "completed")
MAX_TEXT_LENGTH = 100
EDITABLE_FIELDS = ("title", "subject", "deadline", "priority", "est_hours", "status")


class ValidationError(ValueError):
    """A field value breaks a rule from SRS section 3.1."""

    def __init__(self, field_name, message):
        super().__init__(f"{field_name}: {message}")
        self.field_name = field_name
        self.message = message


def parse_date(text, field_name="deadline"):
    """Convert strict 'YYYY-MM-DD' text to a date, or raise ValidationError."""
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
        if parsed.isoformat() == text:          # rejects '2026-1-5'
            return parsed
    except (TypeError, ValueError):
        pass
    raise ValidationError(field_name, "must be a valid date in YYYY-MM-DD format")


def normalize_subject(text):
    """Index/comparison key: collapse inner spaces and ignore case."""
    return " ".join(text.split()).casefold()


def _clean_text(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(field_name, "must not be empty")
    value = value.strip()
    if len(value) > MAX_TEXT_LENGTH:
        raise ValidationError(field_name, f"must be at most {MAX_TEXT_LENGTH} characters")
    return value


def _require_date(value, field_name):
    if isinstance(value, datetime) or not isinstance(value, date):
        raise ValidationError(field_name, "must be a date")
    return value


def _is_whole_number(value):
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass
class Task:
    user_id: int
    title: str
    subject: str
    deadline: date
    priority: int
    est_hours: float
    status: str = "pending"
    created_at: date = field(default_factory=date.today)
    id: Optional[int] = None            # None until the database assigns one

    def __post_init__(self):
        if not _is_whole_number(self.user_id) or self.user_id < 1:
            raise ValidationError("user_id", "must be a positive whole number")
        if self.id is not None and (not _is_whole_number(self.id) or self.id < 1):
            raise ValidationError("id", "must be a positive whole number")
        self.title = _clean_text(self.title, "title")
        self.subject = _clean_text(self.subject, "subject")
        self.deadline = _require_date(self.deadline, "deadline")
        self.created_at = _require_date(self.created_at, "created_at")
        if not _is_whole_number(self.priority) or not 1 <= self.priority <= 5:
            raise ValidationError("priority", "must be a whole number from 1 to 5")
        if (isinstance(self.est_hours, bool) or not isinstance(self.est_hours, (int, float))
                or not math.isfinite(self.est_hours) or self.est_hours <= 0):
            raise ValidationError("est_hours", "must be a number greater than 0")
        self.est_hours = float(self.est_hours)
        if self.status not in VALID_STATUSES:
            raise ValidationError("status", "must be 'pending' or 'completed'")

    @property
    def subject_key(self):
        """Normalized subject, used as the key of the subject hash table."""
        return normalize_subject(self.subject)

    def is_overdue(self, today=None):
        """Pending and due before today. Due today is not overdue."""
        today = today or date.today()
        return self.status == "pending" and self.deadline < today

    def update(self, **changes):
        """Change editable fields in place. If any value is invalid, nothing changes."""
        for name in changes:
            if name not in EDITABLE_FIELDS:
                raise ValidationError(name, "cannot be edited")
        candidate = replace(self, **changes)    # re-runs all validation
        for name in EDITABLE_FIELDS:
            setattr(self, name, getattr(candidate, name))

    def copy(self):
        """Independent snapshot for undo/redo (all fields are immutable values)."""
        return replace(self)