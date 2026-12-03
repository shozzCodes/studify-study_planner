import unittest

from backend.security import LoginThrottle, hash_password, hash_token, verify_password
from backend.tests.base import PASSWORD, ApiTestCase


class TestSecurityHelpers(unittest.TestCase):
    def test_hash_and_verify(self):
        stored = hash_password("secret123", "ab" * 16, 1000)
        self.assertTrue(stored.startswith("pbkdf2_sha256$1000$"))
        self.assertTrue(verify_password("secret123", "ab" * 16, stored))
        self.assertFalse(verify_password("secret124", "ab" * 16, stored))
        self.assertFalse(verify_password("secret123", "cd" * 16, stored))

    def test_verify_never_raises(self):
        for stored in ("", "junk", "md5$1$00", "pbkdf2_sha256$x$00", None):
            self.assertFalse(verify_password("secret123", "ab" * 16, stored))

    def test_token_hash_is_stable_and_not_the_token(self):
        self.assertEqual(hash_token("abc"), hash_token("abc"))
        self.assertNotIn("abc", hash_token("abc"))

    def test_throttle_blocks_then_expires(self):
        now = [0.0]
        throttle = LoginThrottle(max_failures=3, window_seconds=60, clock=lambda: now[0])
        for _ in range(3):
            throttle.check("a")
            throttle.failure("a")
        with self.assertRaises(Exception) as caught:
            throttle.check("a")
        self.assertEqual(caught.exception.status, 429)
        throttle.check("b")                       # other users are unaffected
        now[0] = 61
        throttle.check("a")                       # the window has passed

    def test_throttle_success_resets(self):
        throttle = LoginThrottle(max_failures=2)
        throttle.failure("a")
        throttle.success("a")
        throttle.failure("a")
        throttle.check("a")


class TestAccounts(ApiTestCase):
    def test_register_logs_in_and_returns_the_user(self):
        client = self.anonymous()
        response = client.post("/api/auth/register",
                               json={"username": "carol", "password": PASSWORD,
                                     "display_name": "Carol K"})
        body = response.json()
        self.assertEqual((response.status_code, body["username"], body["display_name"]),
                         (201, "carol", "Carol K"))
        self.assertEqual(body["settings"], {"theme": "light", "week_starts_on": "monday",
                                            "daily_goal_minutes": 120,
                                            "default_session_minutes": 45})
        self.assertNotIn("password_hash", response.text)
        self.assertEqual(client.get("/api/auth/me").json()["username"], "carol")

    def test_display_name_defaults_to_username(self):
        self.assertEqual(self.alice.get("/api/auth/me").json()["display_name"], "alice")

    def test_register_validation(self):
        cases = [({"username": "ab", "password": PASSWORD}, "username"),
                 ({"username": "bad name", "password": PASSWORD}, "username"),
                 ({"username": "carol", "password": "short"}, "password"),
                 ({"username": "carol"}, "password"),
                 ({"username": 5, "password": PASSWORD}, "username"),
                 ({"username": "carol", "password": PASSWORD, "role": "admin"}, "role")]
        for payload, field in cases:
            with self.subTest(payload=payload):
                response = self.anonymous().post("/api/auth/register", json=payload)
                self.assertIn(field, self.fields(response))

    def test_duplicate_username_ignores_case(self):
        response = self.anonymous().post("/api/auth/register",
                                         json={"username": "ALICE", "password": PASSWORD})
        self.assertIn("username", self.fields(response, 409))

    def test_login_and_cookie_flags(self):
        client = self.anonymous()
        response = client.post("/api/auth/login", json={"username": "Alice", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)
        self.assertNotIn("secure", cookie)
        self.assertEqual(client.get("/api/auth/me").status_code, 200)

    def test_secure_flag_follows_settings(self):
        from dataclasses import replace
        from fastapi.testclient import TestClient
        from backend.main import create_app
        app = create_app(replace(self.settings, cookie_secure=True))
        response = TestClient(app).post("/api/auth/login",
                                        json={"username": "alice", "password": PASSWORD})
        self.assertIn("secure", response.headers["set-cookie"].lower())

    def test_failed_logins_look_identical(self):
        wrong = self.anonymous().post("/api/auth/login",
                                      json={"username": "alice", "password": "wrongpass1"})
        unknown = self.anonymous().post("/api/auth/login",
                                        json={"username": "nobody", "password": PASSWORD})
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())

    def test_login_is_throttled_after_repeated_failures(self):
        client = self.anonymous()
        for _ in range(5):
            client.post("/api/auth/login", json={"username": "alice", "password": "wrongpass1"})
        response = client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "too_many_attempts")

    def test_logout_ends_the_session(self):
        self.assertEqual(self.alice.post("/api/auth/logout").status_code, 204)
        self.assertEqual(self.alice.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.alice.post("/api/auth/logout").status_code, 204)

    def test_every_data_route_needs_a_login(self):
        routes = [("GET", "/api/tasks"), ("POST", "/api/tasks"), ("GET", "/api/tasks/1"),
                  ("PATCH", "/api/tasks/1"), ("DELETE", "/api/tasks/1"),
                  ("POST", "/api/tasks/1/restore"), ("GET", "/api/subjects"),
                  ("POST", "/api/subjects"), ("GET", "/api/sessions"), ("POST", "/api/sessions"),
                  ("GET", "/api/dashboard"), ("GET", "/api/analytics"), ("GET", "/api/export"),
                  ("PATCH", "/api/settings"), ("GET", "/api/auth/me"),
                  ("POST", "/api/auth/change-password")]
        for method, path in routes:
            with self.subTest(route=f"{method} {path}"):
                response = self.anonymous().request(method, path, json={})
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["error"]["code"], "unauthorized")

    def test_sessions_survive_an_app_restart(self):
        from fastapi.testclient import TestClient
        from backend.main import create_app
        token = self.alice.cookies.get("session")
        restarted = TestClient(create_app(self.settings))
        restarted.cookies.set("session", token)
        self.assertEqual(restarted.get("/api/auth/me").json()["username"], "alice")

    def test_expired_session_is_rejected(self):
        from backend.db import connect
        conn = connect(self.settings.database_path)
        conn.execute("UPDATE auth_sessions SET expires_at = '2000-01-01T00:00:00+00:00'")
        conn.commit()
        conn.close()
        self.assertEqual(self.alice.get("/api/auth/me").status_code, 401)

    def test_only_the_token_hash_is_stored(self):
        from backend.db import connect
        token = self.alice.cookies.get("session")
        conn = connect(self.settings.database_path)
        stored = [r["token_hash"] for r in conn.execute("SELECT token_hash FROM auth_sessions")]
        conn.close()
        self.assertNotIn(token, stored)
        self.assertIn(hash_token(token), stored)


class TestSettingsAndPassword(ApiTestCase):
    def test_update_settings(self):
        response = self.alice.patch("/api/settings", json={
            "display_name": "Alice A", "theme": "dark", "week_starts_on": "sunday",
            "daily_goal_minutes": 180, "default_session_minutes": 30})
        self.assertEqual(response.status_code, 200)
        user = self.alice.get("/api/auth/me").json()
        self.assertEqual(user["display_name"], "Alice A")
        self.assertEqual(user["settings"], {"theme": "dark", "week_starts_on": "sunday",
                                            "daily_goal_minutes": 180,
                                            "default_session_minutes": 30})

    def test_partial_update_keeps_other_values(self):
        self.alice.patch("/api/settings", json={"theme": "dark"})
        self.alice.patch("/api/settings", json={"daily_goal_minutes": 60})
        settings = self.alice.get("/api/auth/me").json()["settings"]
        self.assertEqual((settings["theme"], settings["daily_goal_minutes"]), ("dark", 60))

    def test_invalid_settings(self):
        for payload in ({"theme": "neon"}, {"week_starts_on": "friday"},
                        {"daily_goal_minutes": 5}, {"daily_goal_minutes": 2000},
                        {"default_session_minutes": 1}, {"display_name": ""},
                        {"display_name": None}, {"daily_goal_minutes": "60"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.alice.patch("/api/settings", json=payload).status_code, 422)

    def test_settings_are_per_user(self):
        self.alice.patch("/api/settings", json={"theme": "dark"})
        self.assertEqual(self.bob.get("/api/auth/me").json()["settings"]["theme"], "light")

    def test_change_password(self):
        other = self.anonymous()
        other.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
        response = self.alice.post("/api/auth/change-password",
                                   json={"current_password": PASSWORD,
                                         "new_password": "brand-new-pass"})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.alice.get("/api/auth/me").status_code, 200)   # this session stays
        self.assertEqual(other.get("/api/auth/me").status_code, 401)        # others end
        login = self.anonymous().post("/api/auth/login",
                                      json={"username": "alice", "password": "brand-new-pass"})
        self.assertEqual(login.status_code, 200)
        old = self.anonymous().post("/api/auth/login",
                                    json={"username": "alice", "password": PASSWORD})
        self.assertEqual(old.status_code, 401)

    def test_change_password_checks_the_current_one(self):
        response = self.alice.post("/api/auth/change-password",
                                   json={"current_password": "wrong-pass",
                                         "new_password": "brand-new-pass"})
        self.assertIn("current_password", self.fields(response))

    def test_new_password_must_be_long_enough(self):
        response = self.alice.post("/api/auth/change-password",
                                   json={"current_password": PASSWORD, "new_password": "short"})
        self.assertIn("new_password", self.fields(response))


if __name__ == "__main__":
    unittest.main()
