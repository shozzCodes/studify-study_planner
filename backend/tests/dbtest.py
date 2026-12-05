"""Safe access to the test database.

The tests ERASE every table before each test. To make that impossible to do by accident:
  1. TEST_DATABASE_URL must be set (otherwise database tests are skipped, not failed);
  2. it must not point at the same database as DATABASE_URL / DIRECT_DATABASE_URL;
  3. the database must carry a marker table, created only by
         python -m backend.tests.prepare_test_db
     so a database that was never explicitly prepared as a test database is never touched.
"""
import os
import unittest
import uuid
from contextlib import contextmanager
from urllib.parse import urlsplit

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

from backend.config import ROOT, redact

load_dotenv(ROOT / ".env", override=False)

MARKER_TABLE = "_test_database_marker"
APP_TABLES = "users, auth_sessions, subjects, tasks, study_sessions"
_verified = set()


def test_url():
    return os.environ.get("TEST_DATABASE_URL", "").strip()


def identity(url):
    """Which database a URL points at; a pooled and a direct URL of one database match."""
    parts = urlsplit(url)
    host = (parts.hostname or parts.query or "local").replace("-pooler", "")
    return (host, parts.port, parts.path)


def refuse_if_real_database(url):
    for name in ("DATABASE_URL", "DIRECT_DATABASE_URL"):
        other = os.environ.get(name, "").strip()
        if other and identity(other) == identity(url):
            raise RuntimeError(f"TEST_DATABASE_URL points at the same database as {name}. "
                               "Tests erase their database: use a separate Neon branch.")


def connect(url, **kwargs):
    return psycopg.connect(url, autocommit=True, row_factory=dict_row, connect_timeout=15, **kwargs)


def has_marker(conn):
    return conn.execute("SELECT to_regclass(%s) AS t", (MARKER_TABLE,)).fetchone()["t"] is not None


def require_url():
    url = test_url()
    if not url:
        raise unittest.SkipTest("TEST_DATABASE_URL is not set; database tests skipped "
                                "(see README: Running the tests).")
    return url


def verify(url):
    """Raise unless it is safe to erase this database."""
    if url in _verified:
        return
    refuse_if_real_database(url)
    with connect(url) as conn:
        if not has_marker(conn):
            raise RuntimeError(f"{redact(url)} is not marked as a test database, so the tests "
                               "will not erase it. If it really is your test branch, run: "
                               "python -m backend.tests.prepare_test_db")
    _verified.add(url)


def reset_database(url=None):
    """Erase all application data (identity counters restart). Guarded; see the module note."""
    url = url or require_url()
    verify(url)
    with connect(url) as conn:
        conn.execute(f"TRUNCATE {APP_TABLES} RESTART IDENTITY CASCADE")
    return url


@contextmanager
def scratch_schema(url):
    """An empty, throw-away schema for tests that need a database with no tables.
    Yields connection kwargs that make a connection use it."""
    verify(url)
    name = f"scratch_{uuid.uuid4().hex[:10]}"
    with connect(url) as conn:
        conn.execute(f'CREATE SCHEMA "{name}"')
    try:
        yield name, {"options": f"-c search_path={name}"}
    finally:
        with connect(url) as conn:
            conn.execute(f'DROP SCHEMA "{name}" CASCADE')
