"""Application factory. Run with:
    uvicorn backend.main:create_app --factory --reload
"""
from fastapi import FastAPI

from backend.api import auth_routes, inspector_routes, task_routes
from backend.api.errors import register_error_handlers
from backend.config import Settings
from backend.repository.db import Database
from backend.repository.task_repository import TaskRepository
from backend.repository.user_repository import SessionRepository, UserRepository
from backend.services.auth_service import AuthService
from backend.services.planner import PlannerService


def create_app(settings=None, password_iterations=None):
    settings = settings or Settings.from_env()
    database = Database(settings.database_path)
    database.create_schema()

    auth_options = {} if password_iterations is None else {"iterations": password_iterations}
    app = FastAPI(title="Smart Study Planner & Manager")
    app.state.settings = settings
    app.state.planner = PlannerService(TaskRepository(database))
    app.state.auth = AuthService(UserRepository(database), SessionRepository(database),
                                 **auth_options)

    register_error_handlers(app)
    app.include_router(auth_routes.router)
    app.include_router(task_routes.router)
    app.include_router(inspector_routes.router)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    return app