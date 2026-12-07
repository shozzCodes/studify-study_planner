"""Application factory. Run with:
    python -m backend.migrate                                  (once, and after every update)
    uvicorn backend.main:create_app --factory --reload
"""
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import Settings, redact
from backend.db import create_pool
from backend.deps import DB
from backend.errors import AppError, register_error_handlers
from backend.migrate import pending_migrations
from backend.routers import auth, insights, sessions, subjects, tasks
from backend.security import LoginThrottle

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data:; "
                                "style-src 'self' 'unsafe-inline'; script-src 'self'; "
                                "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"),
}


def _open_pool(settings):
    """Open the pool and make sure the database exists and is fully migrated."""
    pool = create_pool(settings)
    pool.open()
    try:
        with pool.connection() as conn:
            pending = pending_migrations(conn)
    except psycopg.OperationalError as error:
        pool.close()
        raise RuntimeError(f"Cannot connect to the database ({redact(settings.database_url)}): "
                           f"{str(error).splitlines()[0]}") from None
    except Exception:
        pool.close()
        raise
    if pending:
        pool.close()
        raise RuntimeError("The database schema is out of date (pending migrations: "
                           f"{', '.join(m.version for m in pending)}). "
                           "Run:  python -m backend.migrate")
    return pool


def create_app(settings=None):
    settings = settings or Settings.from_env()
    pool = _open_pool(settings)

    @asynccontextmanager
    async def lifespan(app):
        yield
        pool.close()

    app = FastAPI(
        title="Smart Study Planner", lifespan=lifespan, redoc_url=None,
        docs_url="/api/docs" if settings.docs_enabled else None,
        openapi_url="/api/openapi.json" if settings.docs_enabled else None)
    app.state.settings = settings
    app.state.pool = pool
    app.state.throttle = LoginThrottle()
    register_error_handlers(app)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            # Account data must never be stored by a browser cache or a CDN such as Vercel's.
            response.headers.setdefault("Cache-Control", "no-store")
        if settings.app_env == "production":
            # Tell browsers to use HTTPS only for this host (a year).
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

    if settings.cors_allowed_origins:       # off unless the frontend calls the API cross-origin
        app.add_middleware(
            CORSMiddleware, allow_origins=list(settings.cors_allowed_origins),
            allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Content-Type"], max_age=600)

    for module in (auth, subjects, tasks, sessions, insights):
        app.include_router(module.router)

    @app.get("/api/health", tags=["system"])
    def health():
        """Liveness: the process is up. Does not touch the database."""
        return {"status": "ok"}

    @app.get("/api/health/ready", tags=["system"])
    def ready(db: DB):
        """Readiness: the database answers."""
        db.execute("SELECT 1")
        return {"status": "ready"}

    _serve_frontend(app, Path(settings.frontend_dir))
    return app


def _serve_frontend(app, dist):
    """Serve the built React app when it is present (local use); unknown non-API paths get
    index.html so client-side routes work. Not used when the frontend is hosted separately."""
    index = dist / "index.html"
    if not index.is_file():
        return
    root = dist.resolve()
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise AppError(404, "not_found", "Not found.")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
