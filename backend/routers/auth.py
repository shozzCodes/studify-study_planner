"""Accounts: register, log in, log out, current user, settings, password."""
from fastapi import APIRouter, Request, Response

from backend.deps import DB, CurrentUser
from backend.errors import AppError, invalid
from backend.repos import users
from backend.schemas import LoginIn, PasswordChangeIn, RegisterIn, SettingsPatch
from backend.security import hash_password, new_salt, verify_password

router = APIRouter(prefix="/api", tags=["account"])

_DUMMY_SALT = new_salt()
_DUMMY_HASH = hash_password("not-a-real-password", _DUMMY_SALT, 1000)


def _set_cookie(request, response, token):
    settings = request.app.state.settings
    response.set_cookie(settings.cookie_name, token, max_age=settings.session_days * 86400,
                        httponly=True, samesite="lax", secure=settings.cookie_secure, path="/")


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: DB):
    settings = request.app.state.settings
    salt = new_salt()
    user_id = users.create(db, body.username,
                           hash_password(body.password, salt, settings.password_iterations),
                           salt, body.display_name)
    _set_cookie(request, response, users.start_session(db, user_id, settings.session_days))
    return users.public(users.by_id(db, user_id))


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response, db: DB):
    settings = request.app.state.settings
    throttle = request.app.state.throttle
    key = body.username.lower()
    throttle.check(key)
    row = users.by_username(db, body.username)
    if row is None:                       # spend the same time as for a real account
        verify_password(body.password, _DUMMY_SALT, _DUMMY_HASH)
    if row is None or not verify_password(body.password, row["salt"], row["password_hash"]):
        throttle.failure(key)
        raise AppError(401, "invalid_credentials", "Invalid username or password.")
    throttle.success(key)
    _set_cookie(request, response, users.start_session(db, row["id"], settings.session_days))
    return users.public(row)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: DB):
    settings = request.app.state.settings
    users.end_session(db, request.cookies.get(settings.cookie_name))
    response = Response(status_code=204)
    response.delete_cookie(settings.cookie_name, path="/", httponly=True, samesite="lax",
                           secure=settings.cookie_secure)
    return response


@router.get("/auth/me")
def me(user: CurrentUser):
    return users.public(user)


@router.patch("/settings")
def update_settings(body: SettingsPatch, user: CurrentUser, db: DB):
    return users.public(users.update_settings(db, user["id"], body.model_dump(exclude_unset=True)))


@router.post("/auth/change-password", status_code=204)
def change_password(body: PasswordChangeIn, request: Request, user: CurrentUser, db: DB):
    settings = request.app.state.settings
    if not verify_password(body.current_password, user["salt"], user["password_hash"]):
        raise invalid("current_password", "Your current password is not correct.")
    salt = new_salt()
    users.set_password(db, user["id"],
                       hash_password(body.new_password, salt, settings.password_iterations),
                       salt, keep_token=request.cookies.get(settings.cookie_name))
    return Response(status_code=204)
