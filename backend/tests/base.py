import unittest
from dataclasses import replace
from datetime import date, timedelta

import psycopg
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from backend.config import Settings
from backend.main import create_app
from backend.tests import dbtest

PASSWORD = "password1"
TODAY = date.today()


def day(offset=0):
    return (TODAY + timedelta(days=offset)).isoformat()


class ApiTestCase(unittest.TestCase):
    """Each test starts from an empty test database with two logged-in users, alice and bob.

    Needs TEST_DATABASE_URL (see backend/tests/dbtest.py); otherwise the tests are skipped."""

    def setUp(self):
        self.url = dbtest.reset_database()
        self.settings = Settings(database_url=self.url, frontend_dir="/nonexistent",
                                 password_iterations=1000, db_pool_max=8)
        self.app = self.make_app()
        self.alice = self.new_user("alice")
        self.bob = self.new_user("bob")

    def make_app(self, **changes):
        """A new app on the same database (for 'server restart' style tests)."""
        app = create_app(replace(self.settings, **changes))
        self.addCleanup(app.state.pool.close)
        return app

    def sql(self, query, params=()):
        """Run one statement directly against the test database; returns rows as dicts."""
        with psycopg.connect(self.url, autocommit=True, row_factory=dict_row) as conn:
            cursor = conn.execute(query, params)
            return cursor.fetchall() if cursor.description else []

    def anonymous(self):
        return TestClient(self.app)

    def new_user(self, name, **extra):
        client = TestClient(self.app)
        response = client.post("/api/auth/register",
                               json={"username": name, "password": PASSWORD, **extra})
        self.assertEqual(response.status_code, 201, response.text)
        return client

    def make(self, client, path, expect=201, **data):
        response = client.post(path, json=data)
        self.assertEqual(response.status_code, expect, response.text)
        return response.json()

    def task(self, client=None, **overrides):
        return self.make(client or self.alice, "/api/tasks",
                         **{"title": "Task", **overrides})

    def subject(self, client=None, name="Math", **overrides):
        return self.make(client or self.alice, "/api/subjects", name=name, **overrides)

    def session(self, client=None, **overrides):
        """A finished focus session. By default the whole timer length was logged."""
        data = {"session_date": day(), "start_time": "09:00", "duration_minutes": 45}
        data.update(overrides)
        data.setdefault("actual_minutes", data["duration_minutes"])
        return self.make(client or self.alice, "/api/sessions", **data)

    def titles(self, response):
        self.assertEqual(response.status_code, 200, response.text)
        return [t["title"] for t in response.json()]

    def fields(self, response, status=422):
        self.assertEqual(response.status_code, status, response.text)
        return response.json()["error"]["fields"]
