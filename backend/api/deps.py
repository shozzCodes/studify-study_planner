"""Shared route dependencies."""
from fastapi import HTTPException, Request

from backend.models.user import User


def get_planner(request: Request):
    return request.app.state.planner


def get_auth(request: Request):
    return request.app.state.auth


def current_user(request: Request) -> User:
    """The logged-in user, from the session cookie. Raises HTTP 401 otherwise."""
    token = request.cookies.get(request.app.state.settings.cookie_name)
    user = request.app.state.auth.user_for_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="not logged in")
    return user