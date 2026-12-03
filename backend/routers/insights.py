from datetime import date

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from backend.deps import DB, CurrentUser
from backend.repos import insights, sessions, subjects, tasks, users
from backend.repos.common import date_param, now_iso, utc_today

router = APIRouter(prefix="/api", tags=["insights"])


def _today(value):
    return date_param("today", value, default=utc_today())


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: DB, today: str | None = None):
    return insights.dashboard(db, user, _today(today))


@router.get("/analytics")
def analytics(user: CurrentUser, db: DB, days: int = Query(30, ge=7, le=365),
              today: str | None = None):
    return insights.analytics(db, user, days, _today(today))


@router.get("/export")
def export(user: CurrentUser, db: DB):
    """Everything the user owns, as a downloadable JSON file."""
    uid = user["id"]
    data = {"exported_at": now_iso(), "user": users.public(user),
            "subjects": subjects.list_all(db, uid),
            "tasks": tasks.list_tasks(db, uid),
            "study_sessions": sessions.list_sessions(db, uid)}
    name = f"study-planner-export-{date.today().isoformat()}.json"
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="{name}"'})
