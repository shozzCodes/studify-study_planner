"""Subjects, with task and study statistics."""
import sqlite3

from backend.errors import AppError, invalid, not_found
from backend.repos.common import now_iso

STAT_SQL = """
SELECT s.*,
  (SELECT COUNT(*) FROM tasks t WHERE t.subject_id = s.id AND t.deleted_at IS NULL
                                  AND t.completed_on IS NULL)        AS open_tasks,
  (SELECT COUNT(*) FROM tasks t WHERE t.subject_id = s.id AND t.deleted_at IS NULL
                                  AND t.completed_on IS NOT NULL)    AS completed_tasks,
  (SELECT COALESCE(SUM(COALESCE(ss.actual_minutes, ss.duration_minutes)), 0)
     FROM study_sessions ss WHERE ss.subject_id = s.id AND ss.status = 'completed')
                                                                     AS study_minutes,
  (SELECT COUNT(*) FROM study_sessions ss WHERE ss.subject_id = s.id
                                            AND ss.status = 'completed') AS sessions_completed,
  (SELECT COUNT(*) FROM study_sessions ss WHERE ss.subject_id = s.id
                                            AND ss.status = 'planned')   AS sessions_planned
FROM subjects s
"""


def to_dict(row):
    total = row["open_tasks"] + row["completed_tasks"]
    return {
        "id": row["id"], "name": row["name"], "description": row["description"],
        "color": row["color"], "created_at": row["created_at"],
        "stats": {
            "open_tasks": row["open_tasks"], "completed_tasks": row["completed_tasks"],
            "total_tasks": total,
            "progress": round(row["completed_tasks"] / total, 4) if total else 0,
            "study_minutes": row["study_minutes"],
            "sessions_completed": row["sessions_completed"],
            "sessions_planned": row["sessions_planned"],
        },
    }


def list_all(conn, user_id):
    rows = conn.execute(STAT_SQL + " WHERE s.user_id = ? ORDER BY s.name", (user_id,))
    return [to_dict(r) for r in rows]


def get(conn, user_id, subject_id):
    row = conn.execute(STAT_SQL + " WHERE s.user_id = ? AND s.id = ?",
                       (user_id, subject_id)).fetchone()
    if row is None:
        raise not_found("Subject")
    return to_dict(row)


def ensure_owned(conn, user_id, subject_id):
    """Raise a validation error unless the subject exists and belongs to this user."""
    if subject_id is None:
        return
    found = conn.execute("SELECT 1 FROM subjects WHERE id = ? AND user_id = ?",
                         (subject_id, user_id)).fetchone()
    if found is None:
        raise invalid("subject_id", "Choose one of your subjects.")


def _name_taken():
    return AppError(409, "subject_exists", "You already have a subject with this name.",
                    {"name": "You already have a subject with this name."})


def create(conn, user_id, data):
    try:
        cursor = conn.execute(
            "INSERT INTO subjects (user_id, name, description, color, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, data["name"], data["description"], data["color"], now_iso()))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise _name_taken() from None
    return get(conn, user_id, cursor.lastrowid)


def update(conn, user_id, subject_id, data):
    get(conn, user_id, subject_id)                          # 404 if missing or not yours
    pairs = [(k, data[k]) for k in ("name", "description", "color") if k in data]
    if pairs:
        sets = ", ".join(f"{k} = ?" for k, _ in pairs)
        try:
            conn.execute(f"UPDATE subjects SET {sets} WHERE id = ? AND user_id = ?",
                         [v for _, v in pairs] + [subject_id, user_id])
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            raise _name_taken() from None
    return get(conn, user_id, subject_id)


def delete(conn, user_id, subject_id):
    """Tasks and sessions of the subject are kept; they just lose their subject."""
    get(conn, user_id, subject_id)
    conn.execute("DELETE FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))
    conn.commit()
