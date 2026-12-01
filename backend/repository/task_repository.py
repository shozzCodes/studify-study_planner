"""Task repository: the only code that turns Task objects into SQL rows and back."""
from backend.models.task import Task, parse_date


class TaskNotFoundError(LookupError):
    """No task with this ID belongs to this user."""


def _row_to_task(row):
    """Rebuild a Task from a row. Bad data raises ValidationError."""
    return Task(
        id=row["id"],
        user_id=row["user_id"],
        title=row["title"],
        subject=row["subject"],
        deadline=parse_date(row["deadline"]),
        priority=row["priority"],
        est_hours=row["est_hours"],
        status=row["status"],
        created_at=parse_date(row["created_at"], "created_at"),
    )


class TaskRepository:
    def __init__(self, database):
        self.db = database

    def insert(self, task):
        """Save a task and set task.id. An explicit task.id is kept (used by undo)."""
        columns = "user_id, title, subject, deadline, priority, est_hours, status, created_at"
        values = [task.user_id, task.title, task.subject, task.deadline.isoformat(),
                  task.priority, task.est_hours, task.status, task.created_at.isoformat()]
        if task.id is None:
            sql = f"INSERT INTO tasks ({columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        else:
            sql = f"INSERT INTO tasks (id, {columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
            values.insert(0, task.id)
        with self.db.connection() as conn:
            new_id = conn.execute(sql, values).lastrowid
        task.id = new_id            # only reached if the commit succeeded
        return task

    def update(self, task):
        """Save the editable fields of an existing task of this owner."""
        if task.id is None:
            raise ValueError("cannot update a task that has no id")
        with self.db.connection() as conn:
            cursor = conn.execute(
                "UPDATE tasks SET title = ?, subject = ?, deadline = ?, priority = ?, "
                "est_hours = ?, status = ? WHERE id = ? AND user_id = ?",
                (task.title, task.subject, task.deadline.isoformat(), task.priority,
                 task.est_hours, task.status, task.id, task.user_id))
            if cursor.rowcount == 0:
                raise TaskNotFoundError(f"task {task.id} not found for user {task.user_id}")

    def delete(self, task_id, user_id):
        """Remove one task of this owner."""
        with self.db.connection() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?",
                                  (task_id, user_id))
            if cursor.rowcount == 0:
                raise TaskNotFoundError(f"task {task_id} not found for user {user_id}")

    def load_all(self, user_id):
        """Return all of one user's tasks. The order has no meaning."""
        with self.db.connection() as conn:
            rows = conn.execute("SELECT * FROM tasks WHERE user_id = ?",
                                (user_id,)).fetchall()
        return [_row_to_task(row) for row in rows]