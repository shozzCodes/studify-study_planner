"""Account routes: register, login, logout, current user."""
from fastapi import APIRouter, Depends, Request, Response

from backend.api.deps import current_user, get_auth
from backend.api.schemas import Credentials, UserOut
from backend.models.user import User
from backend.services.auth_service import SESSION_DAYS

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: Credentials, auth=Depends(get_auth)):
    user = auth.register(body.username, body.password)
    return UserOut(id=user.id, username=user.username)


@router.post("/login", response_model=UserOut)
def login(body: Credentials, request: Request, response: Response, auth=Depends(get_auth)):
    token = auth.login(body.username, body.password)
    user = auth.user_for_token(token)
    settings = request.app.state.settings
    response.set_cookie(settings.cookie_name, token, max_age=SESSION_DAYS * 24 * 3600,
                        httponly=True, samesite="lax", secure=settings.cookie_secure,
                        path="/")
    return UserOut(id=user.id, username=user.username)


@router.post("/logout", status_code=204)
def logout(request: Request, user: User = Depends(current_user), auth=Depends(get_auth)):
    settings = request.app.state.settings
    auth.logout(request.cookies.get(settings.cookie_name))
    response = Response(status_code=204)
    response.delete_cookie(settings.cookie_name, path="/", httponly=True,
                           samesite="lax", secure=settings.cookie_secure)
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return UserOut(id=user.id, username=user.username)