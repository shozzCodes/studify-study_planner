import io
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from backend import check_db
from backend.tests import dbtest


class TestCheckDb(unittest.TestCase):
    def run_main(self, env):
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(out):
            with mock.patch("backend.config.load_dotenv"):
                code = check_db.main()
        return code, out.getvalue()

    def test_reports_success_without_printing_credentials(self):
        url = dbtest.require_url()
        dbtest.verify(url)
        code, text = self.run_main({"DATABASE_URL": url})
        self.assertEqual(code, 0, text)
        self.assertIn("round trip", text)
        self.assertIn("Migrations: applied 001, 002", text)
        self.assertNotIn(url, text)

    def test_reports_failure_cleanly(self):
        code, text = self.run_main({"DATABASE_URL": "postgresql://someone:TopSecretPw@127.0.0.1:1/nodb"})
        self.assertEqual(code, 1)
        self.assertIn("FAILED", text)
        self.assertNotIn("TopSecretPw", text)
        self.assertNotIn("someone", text)

    def test_missing_configuration_is_explained(self):
        code, _ = self.run_main({})
        self.assertEqual(code, 1)

    def test_warns_about_swapped_neon_urls(self):
        pooled = "postgresql://u:p@ep-abc-pooler.eu.aws.neon.tech/neondb"
        direct = "postgresql://u:p@ep-abc.eu.aws.neon.tech/neondb"
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("psycopg.connect", side_effect=__import__("psycopg").OperationalError("x")):
            check_db._check("app", direct, expect_pooled=True)
            check_db._check("migrations", pooled, expect_pooled=False)
        self.assertEqual(out.getvalue().count("note:"), 2)


if __name__ == "__main__":
    unittest.main()
