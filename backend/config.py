"""Runtime settings, read from environment variables (no secrets live in code)."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    database_path: str = str(ROOT / "data" / "planner.db")
    frontend_dir: str = str(ROOT / "frontend" / "dist")
    cookie_secure: bool = False          # set COOKIE_SECURE=true when served over HTTPS
    cookie_name: str = "session"
    session_days: int = 7
    password_iterations: int = 600_000   # PBKDF2-HMAC-SHA256

    @classmethod
    def from_env(cls):
        defaults = cls()
        return cls(
            database_path=os.environ.get("DATABASE_PATH", defaults.database_path),
            frontend_dir=os.environ.get("FRONTEND_DIR", defaults.frontend_dir),
            cookie_secure=os.environ.get("COOKIE_SECURE", "false").strip().lower()
            in ("1", "true", "yes"),
        )
