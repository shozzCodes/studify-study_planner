"""Planner service: all business rules. Every change follows the same order:
validate, write to the database, then update memory, then record undo."""
import threading
from contextlib import contextmanager
from datetime import date, datetime

from backend.algorithms.searching import date_range, keyword_search, linear_search
from backend.algorithms.sorting import multi_sort
from backend.models.task import EDITABLE_FIELDS, Task, normalize_subject
from backend.repository.task_repository import TaskNotFoundError
from backend.services.undo_record import UndoRecord
from backend.services.workspace import Workspace
from backend.structures.hash_table import HashTable

_SORT_KEYS = (
    ("deadline", lambda t: t.deadline),
    ("priority", lambda t: t.priority),
    ("title", lambda t: t.title.casefold()),
    ("subject", lambda t: t.subject_key),
    ("est_hours", lambda t: t.est_hours),
)


class NothingToUndoError(LookupError):
    """The undo stack is empty."""


class NothingToRedoError(LookupError):
    """The redo stack is empty."""


def _sort_key(name):
    for known, key in _SORT_KEYS:
        if known == name:
            return key
    raise ValueError(f"cannot sort by {name!r}")


def _is_descending(order):
    if order == "asc":
        return False
    if order == "desc":
        return True
    raise ValueError("order must be 'asc' or 'desc'")


def _build_criteria(sort, order, then_sort, then_order):
    if sort is None:
        if then_sort is not None:
            raise ValueError("then_sort requires sort")
        return []
    criteria = [(_sort_key(sort), _is_descending(order))]
    if then_sort is not None:
        criteria.append((_sort_key(then_sort), _is_descending(then_order)))
    return criteria


def _require_plain_date(value, name):
    if isinstance(value, datetime) or not isinstance(value, date):
        raise ValueError(f"{name} must be a date")


class PlannerService:
    """Business logic for all users. Public methods return copies of tasks, never
    the live objects, so callers cannot corrupt the indexes."""

    def __init__(self, repository, today=date.today):
        self._repo = repository
        self._today = today
        self._workspaces = HashTable()              # user_id -> Workspace
        self._registry_lock = threading.Lock()

    # ----- workspace access -------------------------------------------------

    def _workspace(self, user_id):
        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("user_id must be an integer")
        with self._registry_lock:
            workspace = self._workspaces.get(user_id)
            if workspace is None:
                workspace = Workspace(user_id)
                workspace.load(self._repo.load_all(user_id))
                self._workspaces.put(user_id, workspace)
            return workspace

    @contextmanager
    def _locked(self, user_id):
        workspace = self._workspace(user_id)
        with workspace.lock:
            yield workspace

    @staticmethod
    def _require(workspace, task_id):
        if isinstance(task_id, bool) or not isinstance(task_id, int):
            raise TaskNotFoundError(f"task {task_id!r} not found")
        task = workspace.get(task_id)
        if task is None:
            raise TaskNotFoundError(f"task {task_id} not found")
        return task

    @staticmethod
    def _record(workspace, record):
        workspace.undo_stack.push(record)
        workspace.redo_stack.clear()                # a new action ends the redo chain

    # ----- changes ----------------------------------------------------------

    def add_task(self, user_id, title, subject, deadline, priority, est_hours,
                 status="pending"):
        """Create a task. Raises ValidationError for bad values."""
        task = Task(user_id=user_id, title=title, subject=subject, deadline=deadline,
                    priority=priority, est_hours=est_hours, status=status,
                    created_at=self._today())
        with self._locked(user_id) as workspace:
            self._repo.insert(task)                 # assigns task.id
            workspace.add(task)
            self._record(workspace, UndoRecord("add", task.id, None, task.copy()))
            return task.copy()

    def edit_task(self, user_id, task_id, /, **changes):
        """Change editable fields. All-or-nothing; an edit that changes nothing is ignored."""
        return self._edit(user_id, task_id, changes, "edit")

    def complete_task(self, user_id, task_id):
        return self._edit(user_id, task_id, {"status": "completed"}, "complete")

    def _edit(self, user_id, task_id, changes, action):
        with self._locked(user_id) as workspace:
            live = self._require(workspace, task_id)
            before = live.copy()
            candidate = live.copy()
            candidate.update(**changes)             # validates; nothing changes on error
            if candidate == before:
                return before
            self._repo.update(candidate)
            workspace.update_task(live, changes)
            self._record(workspace, UndoRecord(action, task_id, before, live.copy()))
            return live.copy()

    def delete_task(self, user_id, task_id):
        """Delete a task and return its last state."""
        with self._locked(user_id) as workspace:
            live = self._require(workspace, task_id)
            before = live.copy()
            self._repo.delete(task_id, user_id)
            workspace.remove(task_id)
            self._record(workspace, UndoRecord("delete", task_id, before, None))
            return before

    def undo(self, user_id):
        """Reverse the last action. Raises NothingToUndoError if there is none."""
        with self._locked(user_id) as workspace:
            if workspace.undo_stack.is_empty():
                raise NothingToUndoError("nothing to undo")
            record = workspace.undo_stack.peek()
            self._transition(workspace, record, undo=True)
            workspace.undo_stack.pop()
            workspace.redo_stack.push(record)
            return record.copy()

    def redo(self, user_id):
        """Repeat the last undone action. Raises NothingToRedoError if there is none."""
        with self._locked(user_id) as workspace:
            if workspace.redo_stack.is_empty():
                raise NothingToRedoError("nothing to redo")
            record = workspace.redo_stack.peek()
            self._transition(workspace, record, undo=False)
            workspace.redo_stack.pop()
            workspace.undo_stack.push(record)
            return record.copy()

    def _transition(self, workspace, record, undo):
        """Move a task to the record's before-state (undo) or after-state (redo).
        If anything fails, the stacks are left untouched by the caller."""
        target = record.before if undo else record.after
        source = record.after if undo else record.before
        if target is None:                          # the task must disappear
            self._repo.delete(record.task_id, workspace.user_id)
            workspace.remove(record.task_id)
        elif source is None:                        # the task must come back, same ID
            restored = target.copy()
            self._repo.insert(restored)
            workspace.add(restored)
        else:                                       # restore every editable field
            live = self._require(workspace, record.task_id)
            self._repo.update(target)
            workspace.update_task(
                live, {name: getattr(target, name) for name in EDITABLE_FIELDS})

    # ----- queries ----------------------------------------------------------

    def get_task(self, user_id, task_id):
        with self._locked(user_id) as workspace:
            return self._require(workspace, task_id).copy()

    def list_tasks(self, user_id, sort=None, order="asc", then_sort=None,
                   then_order="asc", subject=None):
        """All tasks (insertion order by default), optionally filtered by subject
        and sorted by one or two keys. Raises ValueError for invalid options."""
        criteria = _build_criteria(sort, order, then_sort, then_order)
        if subject is not None and not isinstance(subject, str):
            raise ValueError("subject must be text")
        with self._locked(user_id) as workspace:
            items = workspace.all_tasks()
            if subject is not None:
                items = workspace.tasks_in_subject(normalize_subject(subject))
                if items is None:
                    return []
            ranked = multi_sort(items, criteria)
            return [ranked[i].copy() for i in range(len(ranked))]

    def search(self, user_id, query):
        """Keyword search in title or subject, ignoring case. ValueError if blank."""
        with self._locked(user_id) as workspace:
            found = keyword_search(workspace.all_tasks(), query)
            return [found[i].copy() for i in range(len(found))]

    def due_between(self, user_id, start, end):
        """Tasks due from start to end, both inclusive. ValueError if start > end."""
        _require_plain_date(start, "start")
        _require_plain_date(end, "end")
        with self._locked(user_id) as workspace:
            found = date_range(workspace.deadline_sorted(), start, end,
                               key=lambda t: t.deadline)
            return [found[i].copy() for i in range(len(found))]

    def study_next(self, user_id, n=5):
        """Top n pending tasks: earliest deadline first, ties by higher priority."""
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError("n must be a positive whole number")
        with self._locked(user_id) as workspace:
            pending = linear_search(workspace.all_tasks(), lambda t: t.status == "pending")
            ranked = multi_sort(pending, [(_sort_key("deadline"), False),
                                          (_sort_key("priority"), True)])
            return [ranked[i].copy() for i in range(min(n, len(ranked)))]