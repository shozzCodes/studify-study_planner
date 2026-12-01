"""Task routes: thin adapters between HTTP and the planner service."""
from contextlib import contextmanager
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response

from backend.api.deps import current_user, get_planner
from backend.api.schemas import TaskCreate, TaskEdit, TaskOut, UndoOut
from backend.models.task import ValidationError, parse_date
from backend.models.user import User

router = APIRouter(prefix="/api", tags=["tasks"])


def task_out(task):
    return TaskOut(id=task.id, title=task.title, subject=task.subject,
                   deadline=task.deadline.isoformat(), priority=task.priority,
                   est_hours=task.est_hours, status=task.status,
                   created_at=task.created_at.isoformat(), overdue=task.is_overdue())


@contextmanager
def _bad_input(field):
    """Turn the planner's ValueError for invalid query options into HTTP 422."""
    try:
        yield
    except ValueError as error:
        raise HTTPException(status_code=422,
                            detail=[{"field": field, "message": str(error)}]) from error


def _undo_out(record, task):
    return UndoOut(action=record.action, task_id=record.task_id,
                   task=None if task is None else task_out(task))


# ----- collection routes (declared before the {task_id} routes) ----------------

@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(user: User = Depends(current_user), planner=Depends(get_planner),
               sort: Optional[str] = None, order: str = "asc",
               then_sort: Optional[str] = None, then_order: str = "asc",
               subject: Optional[str] = None):
    with _bad_input("query"):
        tasks = planner.list_tasks(user.id, sort=sort, order=order, then_sort=then_sort,
                                   then_order=then_order, subject=subject)
    return [task_out(t) for t in tasks]


@router.post("/tasks", status_code=201, response_model=TaskOut)
def create_task(body: TaskCreate, user: User = Depends(current_user),
                planner=Depends(get_planner)):
    task = planner.add_task(user.id, body.title, body.subject, parse_date(body.deadline),
                            body.priority, body.est_hours, body.status)
    return task_out(task)


@router.get("/tasks/search", response_model=list[TaskOut])
def search_tasks(q: str, user: User = Depends(current_user), planner=Depends(get_planner)):
    with _bad_input("q"):
        found = planner.search(user.id, q)
    return [task_out(t) for t in found]


@router.get("/tasks/due", response_model=list[TaskOut])
def tasks_due(start: str, end: str, user: User = Depends(current_user),
              planner=Depends(get_planner)):
    start_date = parse_date(start, "start")
    end_date = parse_date(end, "end")
    with _bad_input("start"):
        found = planner.due_between(user.id, start_date, end_date)
    return [task_out(t) for t in found]


@router.get("/study-next", response_model=list[TaskOut])
def study_next(n: int = 5, user: User = Depends(current_user),
               planner=Depends(get_planner)):
    with _bad_input("n"):
        found = planner.study_next(user.id, n)
    return [task_out(t) for t in found]


@router.post("/undo", response_model=UndoOut)
def undo(user: User = Depends(current_user), planner=Depends(get_planner)):
    record = planner.undo(user.id)
    return _undo_out(record, record.before)


@router.post("/redo", response_model=UndoOut)
def redo(user: User = Depends(current_user), planner=Depends(get_planner)):
    record = planner.redo(user.id)
    return _undo_out(record, record.after)


# ----- single-task routes -------------------------------------------------------

@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, user: User = Depends(current_user),
             planner=Depends(get_planner)):
    return task_out(planner.get_task(user.id, task_id))


@router.put("/tasks/{task_id}", response_model=TaskOut)
def edit_task(task_id: int, body: TaskEdit, user: User = Depends(current_user),
              planner=Depends(get_planner)):
    changes = {name: getattr(body, name) for name in body.model_fields_set}
    if not changes:
        raise ValidationError("body", "give at least one field to change")
    if isinstance(changes.get("deadline"), str):
        changes["deadline"] = parse_date(changes["deadline"])
    return task_out(planner.edit_task(user.id, task_id, **changes))


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, user: User = Depends(current_user),
                planner=Depends(get_planner)):
    planner.delete_task(user.id, task_id)
    return Response(status_code=204)


@router.post("/tasks/{task_id}/complete", response_model=TaskOut)
def complete_task(task_id: int, user: User = Depends(current_user),
                  planner=Depends(get_planner)):
    return task_out(planner.complete_task(user.id, task_id))