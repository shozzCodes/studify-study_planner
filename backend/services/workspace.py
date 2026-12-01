"""One user's in-memory working set: master array, ID index, subject index,
deadline-sorted view, undo/redo stacks and activity log. No database code here."""
import threading

from backend.algorithms.searching import lower_bound
from backend.algorithms.sorting import merge_sort
from backend.structures.dynamic_array import DynamicArray
from backend.structures.hash_table import HashTable
from backend.structures.linked_list import SinglyLinkedList
from backend.structures.stack import Stack

MAX_ACTIVITY = 20


def _index_of(array, task):
    """Position of this exact object in the array. O(n)."""
    for i in range(len(array)):
        if array[i] is task:
            return i
    raise ValueError("task is not in the array")


def _summarize(record):
    shown = record.before if record.before is not None else record.after
    return {"action": record.action, "task_id": record.task_id, "title": shown.title}


class Workspace:
    """Authoritative copy of one user's tasks while the server runs.

    The master array is always sorted by task ID (insertion order). The ID hash
    table owns the lookup; the subject hash table and the deadline view are
    indexes holding references to the same Task objects.
    Callers must hold self.lock while using a workspace.
    """

    def __init__(self, user_id):
        self.user_id = user_id
        self.lock = threading.Lock()
        self.undo_stack = Stack()
        self.redo_stack = Stack()
        self.activity = SinglyLinkedList()      # newest entry first
        self.last_operation = None              # work done by the latest sort/search
        self._tasks = DynamicArray()
        self._by_id = HashTable()
        self._by_subject = HashTable()          # subject_key -> DynamicArray of tasks
        self._deadline_view = None              # None means stale

    def __len__(self):
        return len(self._tasks)

    def load(self, tasks):
        """Fill the workspace from saved tasks. O(n log n)."""
        for task in merge_sort(tasks, key=lambda t: t.id):
            self.add(task)

    def all_tasks(self):
        """The master array (read only by convention)."""
        return self._tasks

    def get(self, task_id):
        """Task with this ID, or None. Average O(1)."""
        return self._by_id.get(task_id)

    def tasks_in_subject(self, subject_key):
        """DynamicArray of tasks with this subject key, or None. Average O(1)."""
        return self._by_subject.get(subject_key)

    def deadline_sorted(self):
        """Tasks sorted ascending by deadline; rebuilt only when stale."""
        if self._deadline_view is None:
            self._deadline_view = merge_sort(self._tasks, key=lambda t: t.deadline)
        return self._deadline_view

    def add(self, task):
        """Add a saved task (it must have an ID). Keeps the master array in ID order."""
        if task.id is None:
            raise ValueError("task must have an id")
        if self._by_id.get(task.id) is not None:
            raise ValueError(f"task {task.id} is already in the workspace")
        position = lower_bound(self._tasks, task.id, key=lambda t: t.id)
        self._tasks.insert(position, task)
        self._by_id.put(task.id, task)
        self._bucket_add(task.subject_key, task)
        self._deadline_view = None

    def remove(self, task_id):
        """Remove a task from every structure and return it."""
        task = self._by_id.get(task_id)
        if task is None:
            raise KeyError(task_id)
        self._by_id.remove(task_id)
        self._tasks.remove_at(_index_of(self._tasks, task))
        self._bucket_remove(task.subject_key, task)
        self._deadline_view = None
        return task

    def update_task(self, task, changes):
        """Apply validated edits to the live task and fix the indexes."""
        old_key = task.subject_key
        task.update(**changes)
        new_key = task.subject_key
        if new_key != old_key:
            self._bucket_remove(old_key, task)
            self._bucket_add(new_key, task)
        self._deadline_view = None

    def log(self, entry):
        """Record an activity entry at the front; drop the oldest beyond the cap."""
        self.activity.push_front(entry)
        if len(self.activity) > MAX_ACTIVITY:
            self.activity.pop_last()

    def clear_history(self):
        """Forget undo, redo and activity history (tasks are untouched)."""
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.activity = SinglyLinkedList()

    def inspect(self):
        """Live internal state for the DSA Inspector. Returns new objects only."""
        return {
            "array": {"size": len(self._tasks), "capacity": self._tasks.capacity,
                      "resize_count": self._tasks.resize_count},
            "id_index": {**self._by_id.stats(), "buckets": self._by_id.bucket_snapshot()},
            "subject_index": {**self._by_subject.stats(),
                              "buckets": self._by_subject.bucket_snapshot()},
            "undo_stack": [_summarize(r) for r in self.undo_stack.snapshot()],
            "redo_stack": [_summarize(r) for r in self.redo_stack.snapshot()],
            "last_operation": None if self.last_operation is None
            else dict(self.last_operation),
        }

    def _bucket_add(self, key, task):
        bucket = self._by_subject.get(key)
        if bucket is None:
            bucket = DynamicArray()
            self._by_subject.put(key, bucket)
        bucket.append(task)

    def _bucket_remove(self, key, task):
        bucket = self._by_subject.get(key)
        bucket.remove_at(_index_of(bucket, task))
        if len(bucket) == 0:
            self._by_subject.remove(key)