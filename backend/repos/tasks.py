"""Tasks. Deleting is soft (so it can be undone); everything else ignores deleted rows."""
from datetime import datetime, timedelta, timezone

from psycopg.errors import ForeignKeyViolation

from backend.errors import invalid, not_found
from backend.repos import subjects
from backend.repos.common import now_iso, utc_today

BASE = """SELECT t.*, s.name AS subject_name, s.color AS subject_color
         FROM tasks t LEFT JOIN subjects s ON s.id = t.subject_id"""

PRIORITY_RANK = "CASE t.priority WHEN 'high' THEN 3 WHEN 'medium' THEN 2 ELSE 1 END"

ORDERS = {      # {d} is ASC or DESC, chosen from a fixed pair, never from user text
    "due_date": f"t.due_date IS NULL, t.due_date {{d}}, {PRIORITY_RANK} DESC, t.id",
    "priority": f"{PRIORITY_RANK} {{d}}, t.due_date IS NULL, t.due_date, t.id",
    "created": "t.id {d}",
    "title": "lower(t.title) {d}, t.id",
}


def to_dict(row):
    subject = None
    if row["subject_id"] is not None:
        subject = {"id": row["subject_id"], "name": row["subject_name"],
                   "color": row["subject_color"]}
    return {"id": row["id"], "title": row["title"], "description": row["description"],
            "priority": row["priority"], "category": row["category"],
            "due_date": row["due_date"], "subject_id": row["subject_id"], "subject": subject,
            "completed": row["completed_on"] is not None, "completed_on": row["completed_on"],
            "created_at": row["created_at"]}


def _escape_like(text):
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_tasks(conn, user_id, status="all", q=None, subject_id=None, priority=None,
               category=None, due_from=None, due_to=None, sort="due_date",
               order="asc", today=None):
    where, params = ["t.user_id = %s", "t.deleted_at IS NULL"], [user_id]
    if status == "open":
        where.append("t.completed_on IS NULL")
    elif status == "completed":
        where.append("t.completed_on IS NOT NULL")
    elif status == "overdue":
        where.append("t.completed_on IS NULL AND t.due_date < %s")
        params.append(today or utc_today())
    if q:
        like = f"%{_escape_like(q)}%"
        where.append("(t.title ILIKE %s ESCAPE '\\' OR t.description ILIKE %s ESCAPE '\\')")
        params += [like, like]
    if subject_id == "none":
        where.append("t.subject_id IS NULL")
    elif subject_id is not None:
        where.append("t.subject_id = %s")
        params.append(subject_id)
    if priority:
        where.append("t.priority = %s")
        params.append(priority)
    if category:
        where.append("t.category = %s")
        params.append(category)
    if due_from:
        where.append("t.due_date >= %s")
        params.append(due_from)
    if due_to:
        where.append("t.due_date <= %s")
        params.append(due_to)
    direction = "DESC" if order == "desc" else "ASC"
    sql = f"{BASE} WHERE {' AND '.join(where)} ORDER BY {ORDERS[sort].format(d=direction)}"
    return [to_dict(r) for r in conn.execute(sql, params)]


def _row(conn, user_id, task_id, include_deleted=False):
    sql = BASE + " WHERE t.id = %s AND t.user_id = %s"
    if not include_deleted:
        sql += " AND t.deleted_at IS NULL"
    row = conn.execute(sql, (task_id, user_id)).fetchone()
    if row is None:
        raise not_found("Task")
    return row


def get(conn, user_id, task_id):
    return to_dict(_row(conn, user_id, task_id))


def create(conn, user_id, data):
    subjects.ensure_owned(conn, user_id, data["subject_id"])
    try:
        row = conn.execute(
            "INSERT INTO tasks (user_id, subject_id, title, description, priority, category, "
            "due_date, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (user_id, data["subject_id"], data["title"], data["description"], data["priority"],
             data["category"], data["due_date"], now_iso())).fetchone()
    except ForeignKeyViolation:       # the subject was deleted a moment ago
        raise invalid("subject_id", "Choose one of your subjects.") from None
    return get(conn, user_id, row["id"])


def update(conn, user_id, task_id, data):
    current = _row(conn, user_id, task_id)
    data = dict(data)
    completed = data.pop("completed", None)
    completed_on = data.pop("completed_on", None)
    if data.get("subject_id") is not None:
        subjects.ensure_owned(conn, user_id, data["subject_id"])
    pairs = [(k, data[k]) for k in
             ("title", "description", "priority", "category", "due_date", "subject_id")
             if k in data]
    if completed is True and current["completed_on"] is None:
        pairs.append(("completed_on", completed_on or utc_today()))
    elif completed is False:
        pairs.append(("completed_on", None))
    if pairs:
        sets = ", ".join(f"{k} = %s" for k, _ in pairs)
        try:
            conn.execute(f"UPDATE tasks SET {sets} WHERE id = %s AND user_id = %s",
                         [v for _, v in pairs] + [task_id, user_id])
        except ForeignKeyViolation:
            raise invalid("subject_id", "Choose one of your subjects.") from None
    return get(conn, user_id, task_id)


def delete(conn, user_id, task_id):
    _row(conn, user_id, task_id)
    purge_before = (datetime.now(timezone.utc) - timedelta(days=1)).replace(microsecond=0)
    with conn.transaction():
        conn.execute("UPDATE tasks SET deleted_at = %s WHERE id = %s AND user_id = %s",
                     (now_iso(), task_id, user_id))
        conn.execute("DELETE FROM tasks WHERE deleted_at IS NOT NULL AND deleted_at < %s",
                     (purge_before.isoformat(),))


def restore(conn, user_id, task_id):
    row = _row(conn, user_id, task_id, include_deleted=True)
    if row["deleted_at"] is None:
        return to_dict(row)
    conn.execute("UPDATE tasks SET deleted_at = NULL WHERE id = %s AND user_id = %s",
                 (task_id, user_id))
    return get(conn, user_id, task_id)
