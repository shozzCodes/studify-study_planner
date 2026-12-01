import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app

PASSWORD = "password1"


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.settings = Settings(database_path=str(Path(self._folder.name) / "test.db"))
        self.app = create_app(self.settings, password_iterations=1000)
        self.alice = self.login_client("alice")
        self.bob = self.login_client("bob")

    def tearDown(self):
        self._folder.cleanup()

    def login_client(self, name, app=None):
        client = TestClient(app or self.app)
        creds = {"username": name, "password": PASSWORD}
        self.assertEqual(client.post("/api/auth/register", json=creds).status_code, 201)
        self.assertEqual(client.post("/api/auth/login", json=creds).status_code, 200)
        return client

    def add(self, client, **overrides):
        data = dict(title="Task", subject="Math", deadline="2027-01-15",
                    priority=3, est_hours=1)
        data.update(overrides)
        response = client.post("/api/tasks", json=data)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    @staticmethod
    def titles(response):
        return "".join(task["title"] for task in response.json())

    @staticmethod
    def fields(response):
        return [item["field"] for item in response.json()["detail"]]


class TestAuth(ApiTestCase):
    def test_health(self):
        response = TestClient(self.app).get("/api/health")
        self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))

    def test_register_returns_only_id_and_username(self):
        response = TestClient(self.app).post(
            "/api/auth/register", json={"username": "carol", "password": PASSWORD})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.json()), {"id", "username"})

    def test_register_duplicate_ignoring_case(self):
        response = TestClient(self.app).post(
            "/api/auth/register", json={"username": "ALICE", "password": PASSWORD})
        self.assertEqual(response.status_code, 409)

    def test_register_invalid_input(self):
        cases = [({"username": "ab", "password": PASSWORD}, "username"),
                 ({"username": "bad name", "password": PASSWORD}, "username"),
                 ({"username": "carol", "password": "short"}, "password"),
                 ({"username": "carol"}, "password"),
                 ({"username": 5, "password": PASSWORD}, "username"),
                 ({}, None)]
        for payload, field in cases:
            with self.subTest(payload=payload):
                response = TestClient(self.app).post("/api/auth/register", json=payload)
                self.assertEqual(response.status_code, 422)
                if field:
                    self.assertIn(field, self.fields(response))

    def test_login_cookie_flags(self):
        response = TestClient(self.app).post(
            "/api/auth/login", json={"username": "alice", "password": PASSWORD})
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)
        self.assertNotIn("secure", cookie)

    def test_secure_flag_follows_the_setting(self):
        settings = Settings(database_path=self.settings.database_path, cookie_secure=True)
        app = create_app(settings, password_iterations=1000)
        response = TestClient(app).post(
            "/api/auth/login", json={"username": "alice", "password": PASSWORD})
        self.assertIn("secure", response.headers["set-cookie"].lower())

    def test_login_failures_look_identical(self):
        wrong = TestClient(self.app).post(
            "/api/auth/login", json={"username": "alice", "password": "wrongpass1"})
        unknown = TestClient(self.app).post(
            "/api/auth/login", json={"username": "nobody", "password": PASSWORD})
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())

    def test_me(self):
        self.assertEqual(self.alice.get("/api/auth/me").json()["username"], "alice")
        self.assertEqual(TestClient(self.app).get("/api/auth/me").status_code, 401)

    def test_logout(self):
        self.assertEqual(self.alice.post("/api/auth/logout").status_code, 204)
        self.assertEqual(self.alice.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.alice.post("/api/auth/logout").status_code, 401)

    def test_protected_routes_need_a_session(self):
        routes = [("GET", "/api/tasks"), ("POST", "/api/tasks"), ("GET", "/api/tasks/1"),
                  ("PUT", "/api/tasks/1"), ("DELETE", "/api/tasks/1"),
                  ("POST", "/api/tasks/1/complete"), ("GET", "/api/tasks/search?q=a"),
                  ("GET", "/api/tasks/due?start=2027-01-01&end=2027-01-02"),
                  ("GET", "/api/study-next"), ("POST", "/api/undo"), ("POST", "/api/redo"),
                  ("GET", "/api/auth/me"), ("POST", "/api/auth/logout")]
        anonymous = TestClient(self.app)
        for method, path in routes:
            with self.subTest(route=f"{method} {path}"):
                self.assertEqual(anonymous.request(method, path, json={}).status_code, 401)


class TestTaskCrud(ApiTestCase):
    def test_create_returns_the_documented_shape(self):
        task = self.add(self.alice, title="Read", est_hours=2)
        self.assertEqual(set(task), {"id", "title", "subject", "deadline", "priority",
                                     "est_hours", "status", "created_at", "overdue"})
        self.assertEqual((task["status"], task["overdue"], task["est_hours"]),
                         ("pending", False, 2.0))
        self.assertEqual(task["created_at"], date.today().isoformat())

    def test_text_is_trimmed(self):
        self.assertEqual(self.add(self.alice, title="  Essay  ")["title"], "Essay")

    def test_client_cannot_set_owner_id_or_creation_date(self):
        task = self.add(self.alice, id=999, user_id=2, created_at="2000-01-01",
                        overdue=True)
        self.assertNotEqual(task["id"], 999)
        self.assertEqual(task["created_at"], date.today().isoformat())
        self.assertFalse(task["overdue"])
        self.assertEqual(self.bob.get(f"/api/tasks/{task['id']}").status_code, 404)

    def test_invalid_create_is_rejected_and_saves_nothing(self):
        cases = [(dict(priority=9), "priority"), (dict(priority="3"), "priority"),
                 (dict(priority=True), "priority"), (dict(priority=3.5), "priority"),
                 (dict(est_hours=0), "est_hours"), (dict(est_hours="1"), "est_hours"),
                 (dict(deadline="2027-02-30"), "deadline"),
                 (dict(deadline="15/01/2027"), "deadline"), (dict(title=""), "title"),
                 (dict(title="x" * 101), "title"), (dict(subject="  "), "subject"),
                 (dict(status="done"), "status")]
        base = dict(title="T", subject="S", deadline="2027-01-15", priority=3, est_hours=1)
        for overrides, field in cases:
            with self.subTest(overrides=overrides):
                response = self.alice.post("/api/tasks", json={**base, **overrides})
                self.assertEqual(response.status_code, 422)
                self.assertIn(field, self.fields(response))
        self.assertEqual(self.alice.get("/api/tasks").json(), [])

    def test_missing_fields_and_broken_json(self):
        self.assertEqual(self.alice.post("/api/tasks", json={}).status_code, 422)
        broken = self.alice.post("/api/tasks", content="not json",
                                 headers={"Content-Type": "application/json"})
        self.assertEqual(broken.status_code, 422)

    def test_overdue_rule(self):
        past = self.add(self.alice, deadline="2020-01-01")
        today = self.add(self.alice, deadline=date.today().isoformat())
        tomorrow = self.add(self.alice, deadline=(date.today() + timedelta(days=1)).isoformat())
        self.assertEqual((past["overdue"], today["overdue"], tomorrow["overdue"]),
                         (True, False, False))
        done = self.alice.post(f"/api/tasks/{past['id']}/complete").json()
        self.assertEqual((done["status"], done["overdue"]), ("completed", False))

    def test_get_one_and_missing(self):
        task = self.add(self.alice)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), task)
        self.assertEqual(self.alice.get("/api/tasks/999").status_code, 404)
        self.assertEqual(self.alice.get("/api/tasks/abc").status_code, 422)

    def test_edit(self):
        task = self.add(self.alice, title="Old")
        response = self.alice.put(f"/api/tasks/{task['id']}",
                                  json={"title": "New", "priority": 5, "deadline": "2027-03-01"})
        self.assertEqual(response.status_code, 200)
        edited = response.json()
        self.assertEqual((edited["title"], edited["priority"], edited["deadline"]),
                         ("New", 5, "2027-03-01"))
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), edited)

    def test_edit_ignores_protected_fields(self):
        task = self.add(self.alice)
        response = self.alice.put(f"/api/tasks/{task['id']}",
                                  json={"title": "X", "user_id": 99, "id": 77,
                                        "created_at": "2000-01-01"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["id"], response.json()["created_at"]),
                         (task["id"], task["created_at"]))
        self.assertEqual(self.bob.get(f"/api/tasks/{task['id']}").status_code, 404)

    def test_empty_or_unknown_only_edit_is_rejected(self):
        task = self.add(self.alice)
        for payload in ({}, {"colour": "red"}, {"user_id": 5}):
            with self.subTest(payload=payload):
                self.assertEqual(self.alice.put(f"/api/tasks/{task['id']}",
                                                json=payload).status_code, 422)

    def test_invalid_edit_changes_nothing(self):
        task = self.add(self.alice, title="Old")
        for payload in ({"title": "New", "priority": 99}, {"title": None},
                        {"deadline": None}, {"priority": "5"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.alice.put(f"/api/tasks/{task['id']}",
                                                json=payload).status_code, 422)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), task)

    def test_delete(self):
        task = self.add(self.alice)
        self.assertEqual(self.alice.delete(f"/api/tasks/{task['id']}").status_code, 204)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").status_code, 404)
        self.assertEqual(self.alice.delete(f"/api/tasks/{task['id']}").status_code, 404)


class TestQueries(ApiTestCase):
    def setUp(self):
        super().setUp()
        for title, day, priority in (("a", 5, 2), ("b", 3, 5), ("c", 5, 4),
                                     ("d", 3, 5), ("e", 5, 2), ("f", 1, 1)):
            self.add(self.alice, title=title, deadline=f"2027-01-{day:02d}", priority=priority)

    def test_default_order_and_sorting(self):
        self.assertEqual(self.titles(self.alice.get("/api/tasks")), "abcdef")
        self.assertEqual(self.titles(self.alice.get("/api/tasks?sort=deadline")), "fbdace")
        self.assertEqual(self.titles(self.alice.get("/api/tasks?sort=priority&order=desc")),
                         "bdcaef")
        self.assertEqual(self.titles(self.alice.get(
            "/api/tasks?sort=deadline&then_sort=priority&then_order=desc")), "fbdcae")

    def test_subject_filter(self):
        self.add(self.alice, title="x", subject="Physics")
        self.assertEqual(self.titles(self.alice.get("/api/tasks?subject=%20PHYSICS%20")), "x")
        self.assertEqual(self.alice.get("/api/tasks?subject=chemistry").json(), [])

    def test_invalid_list_options(self):
        for query in ("sort=colour", "sort=deadline&order=up", "then_sort=priority",
                      "sort=deadline&then_sort=x"):
            with self.subTest(query=query):
                self.assertEqual(self.alice.get(f"/api/tasks?{query}").status_code, 422)

    def test_search(self):
        self.add(self.alice, title="Read chapter", subject="Algebra")
        self.assertEqual(self.titles(self.alice.get("/api/tasks/search?q=ALGEBRA")),
                         "Read chapter")
        self.assertEqual(self.alice.get("/api/tasks/search?q=nothing").json(), [])
        self.assertEqual(self.alice.get("/api/tasks/search?q=%20%20").status_code, 422)
        self.assertEqual(self.alice.get("/api/tasks/search").status_code, 422)

    def test_due_range_includes_every_duplicate(self):
        self.assertEqual(self.titles(self.alice.get(
            "/api/tasks/due?start=2027-01-03&end=2027-01-05")), "bdace")
        self.assertEqual(self.titles(self.alice.get(
            "/api/tasks/due?start=2027-01-05&end=2027-01-05")), "ace")
        self.assertEqual(self.titles(self.alice.get(
            "/api/tasks/due?start=2027-01-01&end=2027-01-01")), "f")
        self.assertEqual(self.alice.get(
            "/api/tasks/due?start=2027-01-02&end=2027-01-02").json(), [])

    def test_due_invalid_input(self):
        for query in ("start=2027-01-09&end=2027-01-03", "start=2027-13-01&end=2027-01-03",
                      "start=2027-01-01", "start=x&end=y"):
            with self.subTest(query=query):
                self.assertEqual(self.alice.get(f"/api/tasks/due?{query}").status_code, 422)

    def test_study_next(self):
        self.assertEqual(self.titles(self.alice.get("/api/study-next")), "fbdca")
        self.assertEqual(self.titles(self.alice.get("/api/study-next?n=3")), "fbd")
        b = self.alice.get("/api/tasks").json()[1]
        self.alice.post(f"/api/tasks/{b['id']}/complete")
        self.assertEqual(self.titles(self.alice.get("/api/study-next")), "fdcae")
        for bad in ("n=0", "n=abc", "n=-1"):
            with self.subTest(query=bad):
                self.assertEqual(self.alice.get(f"/api/study-next?{bad}").status_code, 422)


class TestUndoRedo(ApiTestCase):
    def test_undo_and_redo_add(self):
        task = self.add(self.alice)
        undone = self.alice.post("/api/undo").json()
        self.assertEqual((undone["action"], undone["task_id"], undone["task"]),
                         ("add", task["id"], None))
        self.assertEqual(self.alice.get("/api/tasks").json(), [])
        redone = self.alice.post("/api/redo").json()
        self.assertEqual(redone["task"], task)
        self.assertEqual(self.alice.get("/api/tasks").json(), [task])

    def test_undo_delete_restores_the_same_id_and_state(self):
        task = self.add(self.alice, subject="Data Structures", priority=4)
        self.alice.post(f"/api/tasks/{task['id']}/complete")
        before_delete = self.alice.get(f"/api/tasks/{task['id']}").json()
        self.alice.delete(f"/api/tasks/{task['id']}")
        restored = self.alice.post("/api/undo").json()
        self.assertEqual(restored["task"], before_delete)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), before_delete)

    def test_undo_and_redo_edit(self):
        task = self.add(self.alice, title="Old")
        edited = self.alice.put(f"/api/tasks/{task['id']}", json={"title": "New"}).json()
        self.assertEqual(self.alice.post("/api/undo").json()["task"], task)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), task)
        self.assertEqual(self.alice.post("/api/redo").json()["task"], edited)

    def test_nothing_to_undo_or_redo(self):
        self.assertEqual(self.alice.post("/api/undo").status_code, 409)
        self.assertEqual(self.alice.post("/api/redo").status_code, 409)

    def test_new_action_clears_redo(self):
        self.add(self.alice, title="A")
        self.alice.post("/api/undo")
        self.add(self.alice, title="B")
        self.assertEqual(self.alice.post("/api/redo").status_code, 409)


class TestIsolationAndRestart(ApiTestCase):
    def test_users_cannot_reach_each_others_tasks(self):
        task = self.add(self.alice, title="Private")
        url = f"/api/tasks/{task['id']}"
        self.assertEqual(self.bob.get(url).status_code, 404)
        self.assertEqual(self.bob.put(url, json={"title": "Hacked"}).status_code, 404)
        self.assertEqual(self.bob.delete(url).status_code, 404)
        self.assertEqual(self.bob.post(url + "/complete").status_code, 404)
        self.assertEqual(self.bob.get("/api/tasks").json(), [])
        self.assertEqual(self.bob.post("/api/undo").status_code, 409)
        self.assertEqual(self.alice.get(url).json()["title"], "Private")

    def test_tasks_and_login_survive_a_restart_but_history_does_not(self):
        token = self.alice.cookies.get("session")
        task = self.add(self.alice)
        restarted = TestClient(create_app(self.settings, password_iterations=1000))
        headers = {"Cookie": f"session={token}"}
        self.assertEqual(restarted.get("/api/tasks", headers=headers).json(), [task])
        self.assertEqual(restarted.post("/api/undo", headers=headers).status_code, 409)


if __name__ == "__main__":
    unittest.main()