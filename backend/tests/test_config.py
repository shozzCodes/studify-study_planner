import unittest

from backend.config import ConfigError, Settings, redact

URL = "postgresql://neonuser:SuperSecret@ep-cool-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require"


def load(**env):
    return Settings.from_env(env={"DATABASE_URL": URL, **env})


class TestSettings(unittest.TestCase):
    def test_missing_database_url_has_a_helpful_message(self):
        with self.assertRaises(ConfigError) as caught:
            Settings.from_env(env={})
        self.assertIn("DATABASE_URL", str(caught.exception))
        self.assertIn(".env", str(caught.exception))

    def test_blank_database_url_counts_as_missing(self):
        with self.assertRaises(ConfigError):
            Settings.from_env(env={"DATABASE_URL": "   "})

    def test_rejects_non_postgres_urls_without_echoing_them(self):
        for name in ("DATABASE_URL", "DIRECT_DATABASE_URL"):
            env = {"DATABASE_URL": URL}
            env[name] = "sqlite:///secret-path.db"
            with self.assertRaises(ConfigError) as caught:
                Settings.from_env(env=env)
            self.assertNotIn("secret-path", str(caught.exception))

    def test_secrets_never_appear_in_repr_or_str(self):
        s = load(DIRECT_DATABASE_URL=URL.replace("-pooler", ""))
        for text in (repr(s), str(s)):
            self.assertNotIn("SuperSecret", text)
            self.assertNotIn("neon.tech", text)

    def test_redact_hides_credentials(self):
        text = redact(URL)
        self.assertEqual(text, "ep-cool-pooler.eu-central-1.aws.neon.tech / neondb")
        self.assertNotIn("SuperSecret", text)
        self.assertNotIn("neonuser", text)
        self.assertEqual(redact("postgresql://u:p@/postgres?host=/tmp/x"), "local socket / postgres")

    def test_migration_url_prefers_the_direct_connection(self):
        self.assertEqual(load().migration_url, URL)
        direct = URL.replace("-pooler", "")
        self.assertEqual(load(DIRECT_DATABASE_URL=direct).migration_url, direct)

    def test_development_defaults(self):
        s = load()
        self.assertEqual((s.app_env, s.cookie_secure, s.docs_enabled), ("development", False, True))
        self.assertEqual((s.db_pool_min, s.db_pool_max, s.db_pool_timeout), (0, 5, 10.0))
        self.assertEqual(s.cors_allowed_origins, ())

    def test_production_turns_on_secure_cookies_and_hides_docs(self):
        s = load(APP_ENV="production")
        self.assertEqual((s.cookie_secure, s.docs_enabled), (True, False))
        self.assertTrue(load(APP_ENV="production", ENABLE_DOCS="true").docs_enabled)

    def test_production_refuses_insecure_cookies(self):
        with self.assertRaises(ConfigError):
            load(APP_ENV="production", COOKIE_SECURE="false")

    def test_cookie_secure_can_be_enabled_in_development(self):
        self.assertTrue(load(COOKIE_SECURE="true").cookie_secure)

    def test_unknown_environment_is_rejected(self):
        with self.assertRaises(ConfigError):
            load(APP_ENV="staging")

    def test_cors_origins(self):
        s = load(CORS_ALLOWED_ORIGINS="https://app.example.com/, http://localhost:5173")
        self.assertEqual(s.cors_allowed_origins, ("https://app.example.com", "http://localhost:5173"))

    def test_bad_cors_origins_are_rejected(self):
        for bad in ("*", "https://*.example.com", "http://app.example.com", "app.example.com",
                    "https://app.example.com/path", "ftp://x.example.com"):
            with self.subTest(origin=bad):
                with self.assertRaises(ConfigError):
                    load(CORS_ALLOWED_ORIGINS=bad)

    def test_pool_settings(self):
        s = load(DB_POOL_MIN="1", DB_POOL_MAX="8", DB_POOL_TIMEOUT="3.5")
        self.assertEqual((s.db_pool_min, s.db_pool_max, s.db_pool_timeout), (1, 8, 3.5))

    def test_bad_pool_settings(self):
        for env in ({"DB_POOL_MAX": "0"}, {"DB_POOL_MAX": "x"}, {"DB_POOL_MIN": "9", "DB_POOL_MAX": "3"},
                    {"DB_POOL_TIMEOUT": "0"}, {"DB_POOL_TIMEOUT": "abc"}):
            with self.subTest(env=env):
                with self.assertRaises(ConfigError):
                    load(**env)

    def test_real_environment_variables_override_the_env_file(self):
        import os, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder:
            (__import__("pathlib").Path(folder) / ".env").write_text("DATABASE_URL=postgresql://from-file/x\n")
            with mock.patch("backend.config.ROOT", __import__("pathlib").Path(folder)):
                with mock.patch.dict(os.environ, {"DATABASE_URL": "postgresql://from-env/x"}, clear=True):
                    self.assertEqual(Settings.from_env().database_url, "postgresql://from-env/x")
                with mock.patch.dict(os.environ, {}, clear=True):
                    self.assertEqual(Settings.from_env().database_url, "postgresql://from-file/x")


if __name__ == "__main__":
    unittest.main()
