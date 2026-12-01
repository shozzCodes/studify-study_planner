"""Planner service: all business rules. Every change follows the same order:
validate, write to the database, then update memory, then record undo and activity."""
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from backend.algorithms.counter import Counter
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

SAMPLE_SUBJECTS = ("Mathematics", "Physics", "Data Structures", "English", "Chemistry")
SAMPLE_TOPICS = ("Revise notes", "Practice problems", "Read chapter", "Write summary")
MAX_SAMPLE_TASKS = 50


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

    def __init__(self, repository, today=date.today, now=None):
        self._repo = repository
        self._today = today
        self._now = now or (lambda: datetime.now(timezone.utc))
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

    def _log(self, workspace, action, task_id, title):
        workspace.log({"when": self._now().replace(microsecond=0).isoformat(),
                       "action": action, "task_id": task_id, "title": title})

    @staticmethod
    def _note(workspace, name, counter, results):
        """Remember the work done by the latest sort or search (for the Inspector)."""
        workspace.last_operation = {"name": name, "comparisons": counter.comparisons,
                                    "results": results, "total_tasks": len(workspace)}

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
            self._log(workspace, "add", task.id, task.title)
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
            self._log(workspace, action, task_id, live.title)
            return live.copy()

    def delete_task(self, user_id, task_id):
        """Delete a task and return its last state."""
        with self._locked(user_id) as workspace:
            live = self._require(workspace, task_id)
            before = live.copy()
            self._repo.delete(task_id, user_id)
            workspace.remove(task_id)
            self._record(workspace, UndoRecord("delete", task_id, before, None))
            self._log(workspace, "delete", task_id, before.title)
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
            self._log(workspace, f"undo {record.action}", record.task_id,
                      self._title_of(record))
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
            self._log(workspace, f"redo {record.action}", record.task_id,
                      self._title_of(record))
            return record.copy()

    @staticmethod
    def _title_of(record):
        shown = record.before if record.before is not None else record.after
        return shown.title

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

    def add_sample_tasks(self, user_id, count=20):
        """Add deterministic sample tasks for demonstrations; some are already overdue
        and several share deadlines. Clears undo, redo and activity history afterwards
        and logs one 'seed' entry. Raises ValueError for an invalid count."""
        if (isinstance(count, bool) or not isinstance(count, int)
                or not 1 <= count <= MAX_SAMPLE_TASKS):
            raise ValueError(f"count must be a whole number from 1 to {MAX_SAMPLE_TASKS}")
        today = self._today()
        created = []
        for i in range(count):
            created.append(self.add_task(
                user_id,
                title=f"{SAMPLE_TOPICS[i % len(SAMPLE_TOPICS)]} {i + 1}",
                subject=SAMPLE_SUBJECTS[i % len(SAMPLE_SUBJECTS)],
                deadline=today + timedelta(days=(i * 3) % 21 - 4),
                priority=i % 5 + 1,
                est_hours=1 + (i % 4) * 0.5))
        with self._locked(user_id) as workspace:
            workspace.clear_history()
            self._log(workspace, "seed", None, f"{count} sample tasks")
        return created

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
            counter = Counter()
            ranked = multi_sort(items, criteria, counter)
            self._note(workspace, "merge sort" if criteria else "list (no sorting)",
                       counter, len(ranked))
            return [ranked[i].copy() for i in range(len(ranked))]

    def search(self, user_id, query):
        """Keyword search in title or subject, ignoring case. ValueError if blank."""
        with self._locked(user_id) as workspace:
            counter = Counter()
            found = keyword_search(workspace.all_tasks(), query, counter)
            self._note(workspace, "keyword search (linear)", counter, len(found))
            return [found[i].copy() for i in range(len(found))]

    def due_between(self, user_id, start, end):
        """Tasks due from start to end, both inclusive. ValueError if start > end."""
        _require_plain_date(start, "start")
        _require_plain_date(end, "end")
        with self._locked(user_id) as workspace:
            counter = Counter()
            found = date_range(workspace.deadline_sorted(), start, end,
                               key=lambda t: t.deadline, counter=counter)
            self._note(workspace, "date range (binary search)", counter, len(found))
            return [found[i].copy() for i in range(len(found))]

    def study_next(self, user_id, n=5):
        """Top n pending tasks: earliest deadline first, ties by higher priority."""
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError("n must be a positive whole number")
        with self._locked(user_id) as workspace:
            counter = Counter()
            pending = linear_search(workspace.all_tasks(),
                                    lambda t: t.status == "pending", counter)
            ranked = multi_sort(pending, [(_sort_key("deadline"), False),
                                          (_sort_key("priority"), True)], counter)
            shown = min(n, len(ranked))
            self._note(workspace, "study next (filter + merge sort)", counter, shown)
            return [ranked[i].copy() for i in range(shown)]

    def activity(self, user_id):
        """Recent actions, newest first (at most 20). Returns copies."""
        with self._locked(user_id) as workspace:
            return [dict(entry) for entry in workspace.activity]

    def inspect(self, user_id):
        """Live state of this user's data structures, for the DSA Inspector."""
        with self._locked(user_id) as workspace:
            return workspace.inspect()