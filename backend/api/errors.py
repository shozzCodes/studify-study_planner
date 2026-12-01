"""Maps service and model exceptions to HTTP status codes and one JSON shape:
{"detail": "message"} or {"detail": [{"field": ..., "message": ...}]}."""
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.models.task import ValidationError
from backend.repository.task_repository import TaskNotFoundError
from backend.repository.user_repository import UsernameTakenError
from backend.services.auth_service import InvalidCredentialsError
from backend.services.planner import NothingToRedoError, NothingToUndoError


def _respond(status_code, detail):
    return JSONResponse(status_code=status_code, content={"detail": detail})


def register_error_handlers(app):
    @app.exception_handler(ValidationError)
    async def task_validation(request, exc):
        return _respond(422, [{"field": exc.field_name, "message": exc.message}])

    @app.exception_handler(RequestValidationError)
    async def request_validation(request, exc):
        detail = []
        for error in exc.errors():
            parts = [p for p in error["loc"]
                     if isinstance(p, str) and p not in ("body", "query", "path")]
            detail.append({"field": ".".join(parts) or "request", "message": error["msg"]})
        return _respond(422, detail)

    @app.exception_handler(TaskNotFoundError)
    async def task_not_found(request, exc):
        return _respond(404, "task not found")

    @app.exception_handler(UsernameTakenError)
    async def username_taken(request, exc):
        return _respond(409, "username already taken")

    @app.exception_handler(InvalidCredentialsError)
    async def invalid_credentials(request, exc):
        return _respond(401, "invalid username or password")

    @app.exception_handler(NothingToUndoError)
    async def nothing_to_undo(request, exc):
        return _respond(409, "nothing to undo")

    @app.exception_handler(NothingToRedoError)
    async def nothing_to_redo(request, exc):
        return _respond(409, "nothing to redo")