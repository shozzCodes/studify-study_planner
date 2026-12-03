"""SQLite schema and connections. One short-lived connection per request."""
import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE users (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    username                TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash           TEXT NOT NULL,
    salt                    TEXT NOT NULL,
    display_name            TEXT NOT NULL DEFAULT '',
    theme                   TEXT NOT NULL DEFAULT 'light'
                            CHECK (theme IN ('light', 'dark', 'system')),
    week_starts_on          TEXT NOT NULL DEFAULT 'monday'
                            CHECK (week_starts_on IN ('monday', 'sunday')),
    daily_goal_minutes      INTEGER NOT NULL DEFAULT 120
                            CHECK (daily_goal_minutes BETWEEN 15 AND 1440),
    default_session_minutes INTEGER NOT NULL DEFAULT 45
                            CHECK (default_session_minutes BETWEEN 5 AND 480),
    created_at              TEXT NOT NULL
);

CREATE TABLE auth_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);

CREATE TABLE subjects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    color       TEXT NOT NULL DEFAULT 'blue',
    created_at  TEXT NOT NULL,
    UNIQUE (user_id, name)
);

CREATE TABLE tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id   INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    title        TEXT NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    priority     TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
    category     TEXT NOT NULL DEFAULT 'homework',
    due_date     TEXT,
    completed_on TEXT,
    deleted_at   TEXT,
    created_at   TEXT NOT NULL
);
CREATE INDEX idx_tasks_user_due ON tasks(user_id, due_date);
CREATE INDEX idx_tasks_subject ON tasks(subject_id);

CREATE TABLE study_sessions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id       INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    objective        TEXT NOT NULL DEFAULT '',
    session_date     TEXT NOT NULL,
    start_time       TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 5 AND 480),
    status           TEXT NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'completed')),
    actual_minutes   INTEGER,
    created_at       TEXT NOT NULL
);
CREATE INDEX idx_sessions_user_date ON study_sessions(user_id, session_date);
CREATE INDEX idx_sessions_subject ON study_sessions(subject_id);
"""


def connect(path):
    # check_same_thread=False: FastAPI may set up and tear down a request on different
    # worker threads. A connection is still only used by one request at a time.
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path):
    """Create the schema on first run. Refuses to touch a database from another version."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            has_tables = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' LIMIT 1").fetchone()
            if has_tables:
                raise RuntimeError(
                    f"{path} was created by an older version of this app. "
                    "Delete it or set DATABASE_PATH to a new file.")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        elif version != SCHEMA_VERSION:
            raise RuntimeError(f"unsupported database version {version} in {path}")
        conn.commit()
    finally:
        conn.close()
