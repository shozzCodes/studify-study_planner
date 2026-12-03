"""Application factory. Run with:
    uvicorn backend.main:create_app --factory --reload
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import Settings
from backend.db import init_db
from backend.errors import AppError, register_error_handlers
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


def create_app(settings=None):
    settings = settings or Settings.from_env()
    init_db(settings.database_path)

    app = FastAPI(title="Smart Study Planner", docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json")
    app.state.settings = settings
    app.state.throttle = LoginThrottle()
    register_error_handlers(app)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    for module in (auth, subjects, tasks, sessions, insights):
        app.include_router(module.router)

    @app.get("/api/health", tags=["system"])
    def health():
        return {"status": "ok"}

    _serve_frontend(app, Path(settings.frontend_dir))
    return app


def _serve_frontend(app, dist):
    """Serve the built React app; unknown non-API paths get index.html (client-side routes)."""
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
