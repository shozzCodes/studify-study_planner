"""Database connection helper and schema (SQLite). Contains no task logic."""
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    title      TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 100),
    subject    TEXT NOT NULL CHECK (length(subject) BETWEEN 1 AND 100),
    deadline   TEXT NOT NULL
               CHECK (deadline GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    priority   INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 5),
    est_hours  REAL NOT NULL CHECK (est_hours > 0),
    status     TEXT NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'completed')),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id);
"""


class Database:
    """Opens short-lived connections to one SQLite file."""

    def __init__(self, path):
        self.path = str(path)

    @contextmanager
    def connection(self):
        """Yield a connection; commit on success, roll back on error, always close."""
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")     # off by default in SQLite
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def create_schema(self):
        """Create all tables if they do not exist yet."""
        with self.connection() as conn:
            conn.executescript(SCHEMA)