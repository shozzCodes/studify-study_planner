"""Request bodies. Strict types (the string "5" is not the number 5) and unknown
fields are rejected, so mistakes between frontend and backend show up immediately."""
import re
from datetime import date
from typing import Annotated, ClassVar, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, model_validator

Priority = Literal["low", "medium", "high"]
Category = Literal["homework", "assignment", "project", "exam", "reading", "revision", "other"]
Color = Literal["blue", "green", "violet", "amber", "rose", "teal",
                "orange", "indigo", "pink", "slate"]
Theme = Literal["light", "dark", "system"]
WeekStart = Literal["monday", "sunday"]


def _safe_text(value):
    from backend.repos.common import has_forbidden_characters
    if has_forbidden_characters(value):
        raise ValueError("Contains characters that are not allowed.")
    return value


def text(minimum, maximum):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum,
                                            max_length=maximum), AfterValidator(_safe_text)]


def _check_date(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Enter a valid date (YYYY-MM-DD).")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError("Enter a valid date (YYYY-MM-DD).") from None
    return value


def _check_time(value):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("Enter a valid time (HH:MM).")
    return value


def _check_username(value):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", value):
        raise ValueError("Use 3 to 30 letters, numbers or underscores.")
    return value


IsoDate = Annotated[str, AfterValidator(_check_date)]
Clock = Annotated[str, AfterValidator(_check_time)]
Username = Annotated[str, AfterValidator(_check_username)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128),
                     AfterValidator(_safe_text)]


def minutes(low, high):
    def check(value):
        if not low <= value <= high:
            raise ValueError(f"Must be between {low} and {high} minutes.")
        return value
    return Annotated[int, AfterValidator(check)]


SessionMinutes = minutes(5, 480)


class Body(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Patch(Body):
    """For PATCH bodies: only the fields that were sent are changed."""
    NULLABLE: ClassVar[frozenset] = frozenset()

    @model_validator(mode="after")
    def _no_nulls(self):
        for name in self.model_fields_set:
            if getattr(self, name) is None and name not in self.NULLABLE:
                raise ValueError(f"{name} cannot be empty")
        return self


# ----- accounts -------------------------------------------------------------

class RegisterIn(Body):
    username: Username
    password: Password
    display_name: text(0, 60) = ""


Secret = Annotated[str, StringConstraints(min_length=1, max_length=128), AfterValidator(_safe_text)]


class LoginIn(Body):
    username: text(1, 64)
    password: Secret


class PasswordChangeIn(Body):
    current_password: Secret
    new_password: Password


class SettingsPatch(Patch):
    display_name: text(1, 60) | None = None
    theme: Theme | None = None
    week_starts_on: WeekStart | None = None
    daily_goal_minutes: minutes(15, 1440) | None = None
    default_session_minutes: SessionMinutes | None = None


# ----- subjects -------------------------------------------------------------

class SubjectIn(Body):
    name: text(1, 60)
    description: text(0, 500) = ""
    color: Color = "blue"


class SubjectPatch(Patch):
    name: text(1, 60) | None = None
    description: text(0, 500) | None = None
    color: Color | None = None


# ----- tasks ----------------------------------------------------------------

class TaskIn(Body):
    title: text(1, 200)
    description: text(0, 2000) = ""
    priority: Priority = "medium"
    category: Category = "homework"
    due_date: IsoDate | None = None
    subject_id: int | None = None


class TaskPatch(Patch):
    NULLABLE = frozenset({"due_date", "subject_id", "completed_on"})
    title: text(1, 200) | None = None
    description: text(0, 2000) | None = None
    priority: Priority | None = None
    category: Category | None = None
    due_date: IsoDate | None = None
    subject_id: int | None = None
    completed: bool | None = None
    completed_on: IsoDate | None = None     # the user's local date; used with completed=true


# ----- focus sessions -------------------------------------------------------
# A session is one finished Focus Timer run: when it started, the length the timer was set to,
# and the minutes actually logged.

class SessionIn(Body):
    subject_id: int | None = None
    objective: text(0, 300) = ""
    session_date: IsoDate               # the user's local day the timer was started
    start_time: Clock                   # the user's local time the timer was started
    duration_minutes: SessionMinutes    # the length the timer was set to
    actual_minutes: SessionMinutes      # the time actually logged


class SessionPatch(Patch):
    """A finished session can be relabelled or have its logged time corrected."""
    NULLABLE = frozenset({"subject_id"})
    subject_id: int | None = None
    objective: text(0, 300) | None = None
    actual_minutes: SessionMinutes | None = None
