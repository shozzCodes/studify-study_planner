from typing import Literal

from fastapi import APIRouter, Query, Response

from backend.deps import DB, CurrentUser
from backend.errors import invalid
from backend.repos import tasks
from backend.repos.common import date_param, text_param
from backend.schemas import Category, Priority, TaskIn, TaskPatch

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def subject_filter(value):
    if value is None or value == "none":
        return value
    if value.isdigit():
        return int(value)
    raise invalid("subject_id", "Use a subject id or 'none'.")


@router.get("")
def list_tasks(user: CurrentUser, db: DB,
               q: str | None = Query(None, max_length=100),
               status: Literal["all", "open", "completed", "overdue"] = "all",
               subject_id: str | None = None,
               priority: Priority | None = None,
               category: Category | None = None,
               due_from: str | None = None, due_to: str | None = None,
               sort: Literal["due_date", "priority", "created", "title"] = "due_date",
               order: Literal["asc", "desc"] = "asc",
               today: str | None = None):
    return tasks.list_tasks(
        db, user["id"], status=status, q=text_param("q", q.strip()) if q else None,
        subject_id=subject_filter(subject_id), priority=priority, category=category,
        due_from=date_param("due_from", due_from), due_to=date_param("due_to", due_to),
        sort=sort, order=order, today=date_param("today", today))


@router.post("", status_code=201)
def create_task(body: TaskIn, user: CurrentUser, db: DB):
    return tasks.create(db, user["id"], body.model_dump())


@router.get("/{task_id}")
def get_task(task_id: int, user: CurrentUser, db: DB):
    return tasks.get(db, user["id"], task_id)


@router.patch("/{task_id}")
def update_task(task_id: int, body: TaskPatch, user: CurrentUser, db: DB):
    return tasks.update(db, user["id"], task_id, body.model_dump(exclude_unset=True))


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, user: CurrentUser, db: DB):
    tasks.delete(db, user["id"], task_id)
    return Response(status_code=204)


@router.post("/{task_id}/restore")
def restore_task(task_id: int, user: CurrentUser, db: DB):
    return tasks.restore(db, user["id"], task_id)
