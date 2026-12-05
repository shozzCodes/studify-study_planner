"""Runtime settings, read from environment variables (no secrets live in code).

Locally, values come from a `.env` file in the project root (never committed).
In production, the hosting provider injects them as real environment variables.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


class ConfigError(RuntimeError):
    """A setting is missing or invalid. Messages never contain secret values."""


def redact(url):
    """Describe a database URL without its user name or password: 'host / database'."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if not host:                      # unix-socket style URL (local development)
            host = "local socket"
        return f"{host} / {parts.path.lstrip('/') or '(default database)'}"
    except ValueError:
        return "(unreadable database URL)"


def _flag(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _number(env, name, default, low, high):
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw) if isinstance(default, float) else int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number.") from None
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low} and {high}.")
    return value


def _origins(raw):
    """CORS origins: comma-separated, exact origins only (credentials are allowed)."""
    origins = []
    for item in (raw or "").split(","):
        item = item.strip().rstrip("/")
        if not item:
            continue
        parts = urlsplit(item)
        local = parts.hostname in ("localhost", "127.0.0.1")
        if "*" in item or parts.scheme not in ("http", "https") or not parts.hostname or parts.path:
            raise ConfigError("CORS_ALLOWED_ORIGINS must list exact origins such as "
                              "https://app.example.com (no wildcards, no paths).")
        if parts.scheme == "http" and not local:
            raise ConfigError("CORS_ALLOWED_ORIGINS: use https:// for non-local origins.")
        origins.append(item)
    return tuple(origins)


@dataclass(frozen=True)
class Settings:
    # Secrets: repr=False so they can never appear in logs or error pages by accident.
    database_url: str = field(default="", repr=False)          # pooled URL, used by the app
    direct_database_url: str = field(default="", repr=False)   # direct URL, used by migrations

    app_env: str = "development"            # "development" or "production"
    cookie_secure: bool = False
    cookie_name: str = "session"
    session_days: int = 7
    password_iterations: int = 600_000      # PBKDF2-HMAC-SHA256
    frontend_dir: str = str(ROOT / "frontend" / "dist")
    cors_allowed_origins: tuple = ()
    docs_enabled: bool = True
    db_pool_min: int = 0                    # 0: let every connection close when idle,
    db_pool_max: int = 5                    #    so Neon can scale its compute to zero
    db_pool_timeout: float = 10.0           # seconds a request waits for a free connection

    @property
    def migration_url(self):
        """Migrations need a direct (non-pooled) connection when one is configured."""
        return self.direct_database_url or self.database_url

    @classmethod
    def from_env(cls, env=None, dotenv=True):
        if env is None:
            if dotenv:
                load_dotenv(ROOT / ".env", override=False)    # real env vars always win
            env = os.environ
        get = lambda name, default="": env.get(name, default).strip()  # noqa: E731

        url = get("DATABASE_URL")
        if not url:
            raise ConfigError(
                "DATABASE_URL is not set. Copy .env.example to .env and fill in your "
                "Neon connection string (or set DATABASE_URL in the environment).")
        direct = get("DIRECT_DATABASE_URL")
        for name, value in (("DATABASE_URL", url), ("DIRECT_DATABASE_URL", direct)):
            if value and not value.startswith(("postgresql://", "postgres://")):
                raise ConfigError(f"{name} must start with postgresql://")

        app_env = get("APP_ENV", "development").lower()
        if app_env not in ("development", "production"):
            raise ConfigError("APP_ENV must be 'development' or 'production'.")
        production = app_env == "production"

        cookie_secure = _flag(get("COOKIE_SECURE")) if get("COOKIE_SECURE") else production
        if production and not cookie_secure:
            raise ConfigError("COOKIE_SECURE cannot be false when APP_ENV=production.")

        pool_min = _number(env, "DB_POOL_MIN", 0, 0, 50)
        pool_max = _number(env, "DB_POOL_MAX", 5, 1, 50)
        if pool_min > pool_max:
            raise ConfigError("DB_POOL_MIN cannot be larger than DB_POOL_MAX.")

        return cls(
            database_url=url,
            direct_database_url=direct,
            app_env=app_env,
            cookie_secure=cookie_secure,
            frontend_dir=get("FRONTEND_DIR") or str(ROOT / "frontend" / "dist"),
            cors_allowed_origins=_origins(get("CORS_ALLOWED_ORIGINS")),
            docs_enabled=_flag(get("ENABLE_DOCS")) if get("ENABLE_DOCS") else not production,
            db_pool_min=pool_min,
            db_pool_max=pool_max,
            db_pool_timeout=_number(env, "DB_POOL_TIMEOUT", 10.0, 1.0, 120.0),
        )
