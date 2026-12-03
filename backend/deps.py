"""Shared route dependencies: a database connection per request and the logged-in user."""
import sqlite3
from typing import Annotated

from fastapi import Depends, Request

from backend.db import connect
from backend.errors import AppError
from backend.repos import users


def get_db(request: Request):
    conn = connect(request.app.state.settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


DB = Annotated[sqlite3.Connection, Depends(get_db)]


def current_user(request: Request, db: DB):
    token = request.cookies.get(request.app.state.settings.cookie_name)
    user = users.user_for_token(db, token)
    if user is None:
        raise AppError(401, "unauthorized", "Please log in to continue.")
    return user


CurrentUser = Annotated[dict, Depends(current_user)]
