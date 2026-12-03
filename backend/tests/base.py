import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app

PASSWORD = "password1"
TODAY = date.today()


def day(offset=0):
    return (TODAY + timedelta(days=offset)).isoformat()


class ApiTestCase(unittest.TestCase):
    """Each test gets a fresh database and two logged-in users, alice and bob."""

    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.settings = Settings(database_path=str(Path(self._folder.name) / "test.db"),
                                 frontend_dir=str(Path(self._folder.name) / "no-frontend"),
                                 password_iterations=1000)
        self.app = create_app(self.settings)
        self.alice = self.new_user("alice")
        self.bob = self.new_user("bob")

    def tearDown(self):
        self._folder.cleanup()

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
        data = {"session_date": day(), "start_time": "09:00", "duration_minutes": 45}
        return self.make(client or self.alice, "/api/sessions", **{**data, **overrides})

    def titles(self, response):
        self.assertEqual(response.status_code, 200, response.text)
        return [t["title"] for t in response.json()]

    def fields(self, response, status=422):
        self.assertEqual(response.status_code, status, response.text)
        return response.json()["error"]["fields"]
