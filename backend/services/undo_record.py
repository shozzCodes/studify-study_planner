"""One entry of the undo/redo history."""
from dataclasses import dataclass
from typing import Optional

from backend.models.task import Task


@dataclass(frozen=True)
class UndoRecord:
    """action is 'add', 'edit', 'complete' or 'delete'.

    before and after are full snapshots (copies) of the task; None means the task
    did not exist in that state (before is None for add, after is None for delete).
    """
    action: str
    task_id: int
    before: Optional[Task]
    after: Optional[Task]

    def copy(self):
        return UndoRecord(self.action, self.task_id,
                          None if self.before is None else self.before.copy(),
                          None if self.after is None else self.after.copy())