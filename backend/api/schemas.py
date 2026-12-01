"""Request and response shapes. These check structure and JSON types only;
the business rules live in the Task and User models."""
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class _Request(BaseModel):
    # strict: "3" is not accepted as 3, true is not accepted as 1.
    # extra="ignore": id, user_id and created_at sent by a client are dropped.
    model_config = ConfigDict(strict=True, extra="ignore")


class Credentials(_Request):
    username: str = Field(max_length=256)
    password: str = Field(max_length=256)


class TaskCreate(_Request):
    title: str
    subject: str
    deadline: str                       # kept as text; the Task model checks the format
    priority: int
    est_hours: float
    status: str = "pending"


class TaskEdit(_Request):
    title: Optional[str] = None
    subject: Optional[str] = None
    deadline: Optional[str] = None
    priority: Optional[int] = None
    est_hours: Optional[float] = None
    status: Optional[str] = None


class UserOut(BaseModel):
    id: int
    username: str


class TaskOut(BaseModel):
    id: int
    title: str
    subject: str
    deadline: str
    priority: int
    est_hours: float
    status: str
    created_at: str
    overdue: bool


class UndoOut(BaseModel):
    action: str
    task_id: int
    task: Optional[TaskOut]             # the task as it is after the undo/redo; None if gone