"""Runtime settings, read from environment variables (never hard-coded secrets)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_path: str = "study_planner.db"
    cookie_secure: bool = False             # set COOKIE_SECURE=true when served over HTTPS
    cookie_name: str = "session"

    @classmethod
    def from_env(cls):
        return cls(
            database_path=os.environ.get("DATABASE_PATH", "study_planner.db"),
            cookie_secure=os.environ.get("COOKIE_SECURE", "false").strip().lower()
            in ("1", "true", "yes"),
        )