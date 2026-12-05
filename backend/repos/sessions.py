"""Study sessions."""
from psycopg.errors import ForeignKeyViolation

from backend.errors import invalid, not_found
from backend.repos import subjects
from backend.repos.common import now_iso

BASE = """SELECT ss.*, s.name AS subject_name, s.color AS subject_color
         FROM study_sessions ss LEFT JOIN subjects s ON s.id = ss.subject_id"""


def to_dict(row):
    subject = None
    if row["subject_id"] is not None:
        subject = {"id": row["subject_id"], "name": row["subject_name"],
                   "color": row["subject_color"]}
    return {"id": row["id"], "subject_id": row["subject_id"], "subject": subject,
            "objective": row["objective"], "session_date": row["session_date"],
            "start_time": row["start_time"], "duration_minutes": row["duration_minutes"],
            "status": row["status"], "actual_minutes": row["actual_minutes"],
            "created_at": row["created_at"]}


def list_sessions(conn, user_id, date_from=None, date_to=None, subject_id=None, status=None):
    where, params = ["ss.user_id = %s"], [user_id]
    if date_from:
        where.append("ss.session_date >= %s")
        params.append(date_from)
    if date_to:
        where.append("ss.session_date <= %s")
        params.append(date_to)
    if subject_id == "none":
        where.append("ss.subject_id IS NULL")
    elif subject_id is not None:
        where.append("ss.subject_id = %s")
        params.append(subject_id)
    if status:
        where.append("ss.status = %s")
        params.append(status)
    sql = (f"{BASE} WHERE {' AND '.join(where)} "
           "ORDER BY ss.session_date, ss.start_time, ss.id")
    return [to_dict(r) for r in conn.execute(sql, params)]


def get(conn, user_id, session_id):
    row = conn.execute(BASE + " WHERE ss.id = %s AND ss.user_id = %s",
                       (session_id, user_id)).fetchone()
    if row is None:
        raise not_found("Study session")
    return to_dict(row)


def create(conn, user_id, data):
    subjects.ensure_owned(conn, user_id, data["subject_id"])
    try:
        row = conn.execute(
            "INSERT INTO study_sessions (user_id, subject_id, objective, session_date, "
            "start_time, duration_minutes, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "RETURNING id",
            (user_id, data["subject_id"], data["objective"], data["session_date"],
             data["start_time"], data["duration_minutes"], now_iso())).fetchone()
    except ForeignKeyViolation:
        raise invalid("subject_id", "Choose one of your subjects.") from None
    return get(conn, user_id, row["id"])


def update(conn, user_id, session_id, data):
    current = get(conn, user_id, session_id)
    if data.get("subject_id") is not None:
        subjects.ensure_owned(conn, user_id, data["subject_id"])
    pairs = [(k, data[k]) for k in
             ("subject_id", "objective", "session_date", "start_time", "duration_minutes")
             if k in data]
    status = data.get("status", current["status"])
    if status == "completed":
        duration = data.get("duration_minutes", current["duration_minutes"])
        actual = data.get("actual_minutes")
        if actual is None:
            actual = current["actual_minutes"] if current["status"] == "completed" else duration
        pairs += [("status", "completed"), ("actual_minutes", actual)]
    elif "status" in data or "actual_minutes" in data:
        pairs += [("status", "planned"), ("actual_minutes", None)]
    if pairs:
        sets = ", ".join(f"{k} = %s" for k, _ in pairs)
        try:
            conn.execute(f"UPDATE study_sessions SET {sets} WHERE id = %s AND user_id = %s",
                         [v for _, v in pairs] + [session_id, user_id])
        except ForeignKeyViolation:
            raise invalid("subject_id", "Choose one of your subjects.") from None
    return get(conn, user_id, session_id)


def delete(conn, user_id, session_id):
    get(conn, user_id, session_id)
    conn.execute("DELETE FROM study_sessions WHERE id = %s AND user_id = %s",
                 (session_id, user_id))
