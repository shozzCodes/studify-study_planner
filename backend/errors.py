"""One error shape for the whole API:
{"error": {"code": "...", "message": "...", "fields": {"field": "message"}}}"""
import logging

import psycopg
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("planner")


class AppError(Exception):
    def __init__(self, status, code, message, fields=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or {}


def not_found(what):
    return AppError(404, "not_found", f"{what} not found.")


def invalid(field, message):
    return AppError(422, "validation_error", "Please check the highlighted fields.",
                    {field: message})


def _payload(code, message, fields=None):
    return {"error": {"code": code, "message": message, "fields": fields or {}}}


_HTTP_CODES = {401: "unauthorized", 404: "not_found", 405: "method_not_allowed",
               429: "too_many_requests"}


def _friendly(err):
    kind, ctx = err["type"], err.get("ctx") or {}
    if kind == "missing":
        return "This field is required."
    if kind == "string_too_short":
        return ("This field is required." if ctx.get("min_length") == 1
                else f"Must be at least {ctx.get('min_length')} characters.")
    if kind == "string_too_long":
        return f"Must be at most {ctx.get('max_length')} characters."
    if kind == "literal_error":
        return "Choose one of the available options."
    if kind == "extra_forbidden":
        return "This field is not allowed."
    if kind in ("greater_than_equal", "less_than_equal", "greater_than", "less_than"):
        return "Value is out of range."
    if kind == "value_error":
        return err["msg"].removeprefix("Value error, ")
    if kind.endswith("_type") or kind.endswith("_parsing"):
        return "Enter a valid value."
    return err["msg"]


def register_error_handlers(app: FastAPI):
    @app.exception_handler(AppError)
    async def app_error(request, exc):
        return JSONResponse(_payload(exc.code, exc.message, exc.fields), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        fields = {}
        for err in exc.errors():
            parts = [str(p) for p in err["loc"] if p not in ("body", "query", "path")]
            fields.setdefault(".".join(parts) or "request", _friendly(err))
        return JSONResponse(
            _payload("validation_error", "Please check the highlighted fields.", fields),
            status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, exc):
        code = _HTTP_CODES.get(exc.status_code, "error")
        return JSONResponse(_payload(code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(psycopg.OperationalError)
    async def database_unavailable(request, exc):
        # Covers "no free connection in time" (PoolTimeout) and a database that cannot be reached.
        log.warning("database unavailable: %s", type(exc).__name__)
        return JSONResponse(
            _payload("database_unavailable",
                     "The database is temporarily unavailable. Please try again in a moment."),
            status_code=503)

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        log.exception("unhandled error")
        return JSONResponse(_payload("server_error", "Something went wrong on our side."),
                            status_code=500)
