"""Read-only summaries for the dashboard and analytics pages. All "today" values come
from the browser, so day boundaries follow the user's own time zone."""
from datetime import date, timedelta

from backend.repos import sessions, subjects, tasks
from backend.repos.common import shift

MINUTES = "COALESCE(actual_minutes, duration_minutes)"


def streak(conn, user_id, today):
    """Consecutive days with a completed task or study session, ending today
    (or yesterday, if today has no activity yet)."""
    rows = conn.execute(
        "SELECT completed_on AS d FROM tasks WHERE user_id = ? AND deleted_at IS NULL "
        "AND completed_on IS NOT NULL UNION "
        "SELECT session_date FROM study_sessions WHERE user_id = ? AND status = 'completed'",
        (user_id, user_id))
    active = {r["d"] for r in rows}
    day = today if today in active else shift(today, -1)
    count = 0
    while day in active:
        count += 1
        day = shift(day, -1)
    return count


def daily_series(conn, user_id, start, end):
    """One entry per day from start to end: completed study minutes and completed tasks."""
    minutes = {r["d"]: r["m"] for r in conn.execute(
        f"SELECT session_date AS d, SUM({MINUTES}) AS m FROM study_sessions "
        "WHERE user_id = ? AND status = 'completed' AND session_date BETWEEN ? AND ? "
        "GROUP BY session_date", (user_id, start, end))}
    done = {r["d"]: r["n"] for r in conn.execute(
        "SELECT completed_on AS d, COUNT(*) AS n FROM tasks WHERE user_id = ? "
        "AND deleted_at IS NULL AND completed_on BETWEEN ? AND ? GROUP BY completed_on",
        (user_id, start, end))}
    series, day = [], date.fromisoformat(start)
    while day <= date.fromisoformat(end):
        key = day.isoformat()
        series.append({"date": key, "study_minutes": minutes.get(key, 0),
                       "tasks_completed": done.get(key, 0)})
        day += timedelta(days=1)
    return series


def _one(conn, sql, params):
    return conn.execute(sql, params).fetchone()[0] or 0


def dashboard(conn, user, today):
    uid = user["id"]
    week_start = shift(today, -6)
    counts = conn.execute(
        "SELECT COALESCE(SUM(completed_on IS NULL), 0) AS open, "
        "COALESCE(SUM(completed_on IS NOT NULL), 0) AS done, "
        "COALESCE(SUM(completed_on IS NULL AND due_date < ?), 0) AS overdue "
        "FROM tasks WHERE user_id = ? AND deleted_at IS NULL", (today, uid)).fetchone()
    today_tasks = tasks.list_tasks(conn, uid, due_from=today, due_to=today)
    today_tasks.sort(key=lambda t: t["completed"])          # open ones first, order kept
    week = daily_series(conn, uid, week_start, today)
    all_subjects = subjects.list_all(conn, uid)
    return {
        "today": today,
        "totals": {"open_tasks": counts["open"], "completed_tasks": counts["done"],
                   "overdue_tasks": counts["overdue"]},
        "today_tasks": today_tasks,
        "overdue_tasks": tasks.list_tasks(conn, uid, status="overdue", today=today)[:10],
        "upcoming_tasks": tasks.list_tasks(conn, uid, status="open", due_from=shift(today, 1),
                                           due_to=shift(today, 7)),
        "today_sessions": sessions.list_sessions(conn, uid, date_from=today, date_to=today),
        "week": week,
        "completed_this_week": sum(d["tasks_completed"] for d in week),
        "study_minutes_this_week": sum(d["study_minutes"] for d in week),
        "study_minutes_today": week[-1]["study_minutes"],
        "daily_goal_minutes": user["daily_goal_minutes"],
        "streak": streak(conn, uid, today),
        "subjects": [{"id": s["id"], "name": s["name"], "color": s["color"], **s["stats"]}
                     for s in all_subjects],
    }


def analytics(conn, user, days, today):
    uid = user["id"]
    start = shift(today, -(days - 1))
    daily = daily_series(conn, uid, start, today)

    due = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(completed_on IS NOT NULL), 0) AS done "
        "FROM tasks WHERE user_id = ? AND deleted_at IS NULL AND due_date BETWEEN ? AND ?",
        (uid, start, today)).fetchone()
    finished = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(due_date IS NOT NULL AND completed_on <= due_date), 0) "
        "AS on_time, COALESCE(SUM(due_date IS NOT NULL), 0) AS with_due FROM tasks "
        "WHERE user_id = ? AND deleted_at IS NULL AND completed_on BETWEEN ? AND ?",
        (uid, start, today)).fetchone()
    planned = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(status = 'completed'), 0) AS done "
        "FROM study_sessions WHERE user_id = ? AND session_date BETWEEN ? AND ?",
        (uid, start, today)).fetchone()

    by_subject = []
    for s in subjects.list_all(conn, uid):
        by_subject.append({
            "id": s["id"], "name": s["name"], "color": s["color"],
            "study_minutes": _one(
                conn, f"SELECT SUM({MINUTES}) FROM study_sessions WHERE user_id = ? "
                "AND subject_id = ? AND status = 'completed' AND session_date BETWEEN ? AND ?",
                (uid, s["id"], start, today)),
            "tasks_completed": _one(
                conn, "SELECT COUNT(*) FROM tasks WHERE user_id = ? AND subject_id = ? "
                "AND deleted_at IS NULL AND completed_on BETWEEN ? AND ?",
                (uid, s["id"], start, today)),
            "total_tasks": s["stats"]["total_tasks"],
            "completed_tasks": s["stats"]["completed_tasks"],
        })
    loose_minutes = _one(
        conn, f"SELECT SUM({MINUTES}) FROM study_sessions WHERE user_id = ? "
        "AND subject_id IS NULL AND status = 'completed' AND session_date BETWEEN ? AND ?",
        (uid, start, today))
    loose_done = _one(
        conn, "SELECT COUNT(*) FROM tasks WHERE user_id = ? AND subject_id IS NULL "
        "AND deleted_at IS NULL AND completed_on BETWEEN ? AND ?", (uid, start, today))
    if loose_minutes or loose_done:
        by_subject.append({"id": None, "name": "No subject", "color": "slate",
                           "study_minutes": loose_minutes, "tasks_completed": loose_done,
                           "total_tasks": 0, "completed_tasks": 0})

    return {
        "range": {"start": start, "end": today, "days": days},
        "summary": {
            "tasks_completed": finished["n"],
            "tasks_due": due["n"], "tasks_due_completed": due["done"],
            "completion_rate": round(due["done"] / due["n"], 4) if due["n"] else None,
            "on_time_rate": (round(finished["on_time"] / finished["with_due"], 4)
                             if finished["with_due"] else None),
            "study_minutes": sum(d["study_minutes"] for d in daily),
            "sessions_planned": planned["n"], "sessions_completed": planned["done"],
            "streak": streak(conn, uid, today),
        },
        "daily": daily,
        "by_subject": by_subject,
    }
