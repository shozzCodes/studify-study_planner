"""Connection pool, readiness, production switches and start-up checks."""
import unittest
from urllib.parse import quote

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.migrate import migrate
from backend.tests import dbtest
from backend.tests.base import PASSWORD, ApiTestCase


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


class TestProductionMode(ApiTestCase):
    """What a real host does: it provides environment variables, nothing else."""

    def production_client(self, **extra_env):
        env = {"DATABASE_URL": self.url, "APP_ENV": "production", "DB_POOL_MAX": "4", **extra_env}
        settings = Settings.from_env(env=env)
        app = create_app(Settings(**{**settings.__dict__, "password_iterations": 1000}))
        self.addCleanup(app.state.pool.close)
        return TestClient(app)

    def test_production_switches_all_apply_from_environment_variables(self):
        client = self.production_client()
        self.assertEqual(client.get("/api/docs").status_code, 404)
        self.assertEqual(client.get("/api/openapi.json").status_code, 404)
        health = client.get("/api/health")
        self.assertEqual(health.headers["strict-transport-security"], "max-age=31536000")
        self.assertEqual(health.headers["cache-control"], "no-store")
        self.assertIn("frame-ancestors 'none'", health.headers["content-security-policy"])

    def test_session_cookie_is_secure_in_production(self):
        client = self.production_client()
        login = client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        self.assertEqual(login.status_code, 200)
        cookie = login.headers["set-cookie"].lower()
        for flag in ("secure", "httponly", "samesite=lax", "path=/"):
            self.assertIn(flag, cookie)
        self.assertNotIn("domain=", cookie)               # host-only cookie: never shared with other hosts

    def test_development_does_not_send_hsts_or_secure_cookies(self):
        health = self.anonymous().get("/api/health")
        self.assertNotIn("strict-transport-security", health.headers)
        login = self.anonymous().post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        self.assertNotIn("secure", login.headers["set-cookie"].lower().replace("httponly", ""))

    def test_docs_can_be_turned_back_on_in_production(self):
        self.assertEqual(self.production_client(ENABLE_DOCS="true").get("/api/docs").status_code, 200)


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
