"""Shared route dependencies: a database connection per request and the logged-in user."""
from typing import Annotated

from fastapi import Depends, Request
from psycopg import Connection

from backend.errors import AppError
from backend.repos import users


def get_db(request: Request):
    pool = request.app.state.pool
    conn = pool.getconn()          # if none is free in time this raises PoolTimeout -> HTTP 503
    try:
        yield conn
    finally:
        pool.putconn(conn)


DB = Annotated[Connection, Depends(get_db)]


def current_user(request: Request, db: DB):
    token = request.cookies.get(request.app.state.settings.cookie_name)
    user = users.user_for_token(db, token)
    if user is None:
        raise AppError(401, "unauthorized", "Please log in to continue.")
    return user


CurrentUser = Annotated[dict, Depends(current_user)]
