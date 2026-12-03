from fastapi import APIRouter, Response

from backend.deps import DB, CurrentUser
from backend.repos import subjects
from backend.schemas import SubjectIn, SubjectPatch

router = APIRouter(prefix="/api/subjects", tags=["subjects"])


@router.get("")
def list_subjects(user: CurrentUser, db: DB):
    return subjects.list_all(db, user["id"])


@router.post("", status_code=201)
def create_subject(body: SubjectIn, user: CurrentUser, db: DB):
    return subjects.create(db, user["id"], body.model_dump())


@router.get("/{subject_id}")
def get_subject(subject_id: int, user: CurrentUser, db: DB):
    return subjects.get(db, user["id"], subject_id)


@router.patch("/{subject_id}")
def update_subject(subject_id: int, body: SubjectPatch, user: CurrentUser, db: DB):
    return subjects.update(db, user["id"], subject_id, body.model_dump(exclude_unset=True))


@router.delete("/{subject_id}", status_code=204)
def delete_subject(subject_id: int, user: CurrentUser, db: DB):
    subjects.delete(db, user["id"], subject_id)
    return Response(status_code=204)
