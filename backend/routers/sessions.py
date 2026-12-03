from typing import Literal

from fastapi import APIRouter, Response

from backend.deps import DB, CurrentUser
from backend.repos import sessions
from backend.repos.common import date_param
from backend.routers.tasks import subject_filter
from backend.schemas import SessionIn, SessionPatch

router = APIRouter(prefix="/api/sessions", tags=["study sessions"])


@router.get("")
def list_sessions(user: CurrentUser, db: DB, date_from: str | None = None,
                  date_to: str | None = None, subject_id: str | None = None,
                  status: Literal["planned", "completed"] | None = None):
    return sessions.list_sessions(
        db, user["id"], date_from=date_param("date_from", date_from),
        date_to=date_param("date_to", date_to), subject_id=subject_filter(subject_id),
        status=status)


@router.post("", status_code=201)
def create_session(body: SessionIn, user: CurrentUser, db: DB):
    return sessions.create(db, user["id"], body.model_dump())


@router.get("/{session_id}")
def get_session(session_id: int, user: CurrentUser, db: DB):
    return sessions.get(db, user["id"], session_id)


@router.patch("/{session_id}")
def update_session(session_id: int, body: SessionPatch, user: CurrentUser, db: DB):
    return sessions.update(db, user["id"], session_id, body.model_dump(exclude_unset=True))


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: int, user: CurrentUser, db: DB):
    sessions.delete(db, user["id"], session_id)
    return Response(status_code=204)
