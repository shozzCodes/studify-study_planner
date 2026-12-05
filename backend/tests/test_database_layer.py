"""Connection pool, readiness, production switches and start-up checks."""
import unittest
from urllib.parse import quote

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.migrate import migrate
from backend.tests import dbtest
from backend.tests.base import ApiTestCase


def with_schema(url, schema):
    """The same database URL, but every connection uses the given schema."""
    joiner = "&" if "?" in url else "?"
    return f"{url}{joiner}options={quote(f'-c search_path={schema}')}"


class TestHealthAndHeaders(ApiTestCase):
    def test_liveness_and_readiness(self):
        anon = self.anonymous()
        self.assertEqual(anon.get("/api/health").json(), {"status": "ok"})
        self.assertEqual(anon.get("/api/health/ready").json(), {"status": "ready"})

    def test_api_responses_are_never_cacheable(self):
        task = self.task()
        for response in (self.alice.get("/api/tasks"), self.alice.get(f"/api/tasks/{task['id']}"),
                         self.alice.get("/api/tasks/999"), self.alice.get("/api/auth/me"),
                         self.anonymous().get("/api/tasks"), self.anonymous().get("/api/health"),
                         self.alice.post("/api/tasks", json={"title": ""})):
            with self.subTest(url=str(response.url)):
                self.assertEqual(response.headers["cache-control"], "no-store")

    def test_docs_follow_the_setting(self):
        self.assertEqual(self.anonymous().get("/api/docs").status_code, 200)
        production = TestClient(self.make_app(docs_enabled=False))
        self.assertEqual(production.get("/api/docs").status_code, 404)
        self.assertEqual(production.get("/api/openapi.json").status_code, 404)
        self.assertEqual(production.get("/api/health").status_code, 200)


class TestCors(ApiTestCase):
    ORIGIN = "https://my-app.vercel.app"

    def preflight(self, client, origin):
        return client.options("/api/tasks", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type"})

    def test_off_by_default(self):
        response = self.anonymous().get("/api/health", headers={"Origin": self.ORIGIN})
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_allows_only_the_listed_origin_with_credentials(self):
        client = TestClient(self.make_app(cors_allowed_origins=(self.ORIGIN,)))
        allowed = self.preflight(client, self.ORIGIN)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.headers["access-control-allow-origin"], self.ORIGIN)
        self.assertEqual(allowed.headers["access-control-allow-credentials"], "true")
        blocked = self.preflight(client, "https://evil.example.com")
        self.assertNotIn("access-control-allow-origin", blocked.headers)
        simple = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
        self.assertNotIn("access-control-allow-origin", simple.headers)


class TestPool(ApiTestCase):
    def test_busy_pool_gives_a_clean_503_then_recovers(self):
        app = self.make_app(db_pool_max=1, db_pool_timeout=1.0)
        client = TestClient(app)
        held = app.state.pool.getconn()
        try:
            response = client.get("/api/tasks")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "database_unavailable")
            self.assertEqual(client.get("/api/health").status_code, 200)    # liveness needs no database
        finally:
            app.state.pool.putconn(held)
        self.assertEqual(client.get("/api/tasks").status_code, 401)           # served normally again

    def test_connections_are_always_returned_to_the_pool(self):
        task = self.task()
        for _ in range(10):
            self.alice.get("/api/tasks")
            self.alice.get("/api/tasks/99999")                              # 404
            self.alice.post("/api/tasks", json={"title": ""})               # 422
            self.anonymous().get("/api/tasks")                              # 401
            self.alice.patch(f"/api/tasks/{task['id']}", json={"title": "x"})
        stats = self.app.state.pool.get_stats()
        self.assertEqual(stats["pool_size"], stats["pool_available"])
        self.assertEqual(stats.get("requests_waiting", 0), 0)

    def test_pool_settings_are_applied(self):
        pool = self.make_app(db_pool_min=0, db_pool_max=3).state.pool
        self.assertEqual((pool.min_size, pool.max_size), (0, 3))


class TestStartupChecks(unittest.TestCase):
    def test_unreachable_database_gives_a_readable_error_without_the_password(self):
        settings = Settings(database_url="postgresql://someone:TopSecretPw@127.0.0.1:1/nodb",
                            db_pool_timeout=1.0, password_iterations=1000)
        with self.assertRaises(RuntimeError) as caught:
            create_app(settings)
        message = str(caught.exception)
        self.assertIn("Cannot connect to the database", message)
        self.assertIn("127.0.0.1", message)
        self.assertNotIn("TopSecretPw", message)
        self.assertNotIn("someone", message)

    def test_unmigrated_database_stops_the_app_with_instructions(self):
        url = dbtest.require_url()
        with dbtest.scratch_schema(url) as (schema, kw):
            settings = Settings(database_url=with_schema(url, schema), password_iterations=1000,
                                db_pool_timeout=5.0)
            with self.assertRaises(RuntimeError) as caught:
                create_app(settings)
            self.assertIn("python -m backend.migrate", str(caught.exception))
            self.assertIn("001", str(caught.exception))
            migrate(url, **kw)                                           # now it can start
            app = create_app(settings)
            try:
                self.assertEqual(TestClient(app).get("/api/health/ready").status_code, 200)
            finally:
                app.state.pool.close()


if __name__ == "__main__":
    unittest.main()
