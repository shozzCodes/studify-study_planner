"""One user's in-memory working set: master array, ID index, subject index,
deadline-sorted view, and the undo/redo stacks. No database code here."""
import threading

from backend.algorithms.searching import lower_bound
from backend.algorithms.sorting import merge_sort
from backend.structures.dynamic_array import DynamicArray
from backend.structures.hash_table import HashTable
from backend.structures.stack import Stack


def _index_of(array, task):
    """Position of this exact object in the array. O(n)."""
    for i in range(len(array)):
        if array[i] is task:
            return i
    raise ValueError("task is not in the array")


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