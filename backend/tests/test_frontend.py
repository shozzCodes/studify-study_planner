import re
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import FRONTEND_DIR
from backend.tests.test_api import ApiTestCase

# ids the script looks up in other ways than $("id")
DYNAMIC_IDS = ["error", "info", "tab-tasks", "tab-inspector",
               "panel-tasks", "panel-inspector"]


class TestFrontendServing(ApiTestCase):
    def test_index_page_and_security_policy(self):
        response = TestClient(self.app).get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers["content-type"])
        self.assertIn("Smart Study Planner", response.text)
        policy = response.headers["content-security-policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)

    def test_script_and_style_are_served_with_correct_types(self):
        client = TestClient(self.app)
        script = client.get("/static/app.js")
        style = client.get("/static/style.css")
        self.assertEqual((script.status_code, style.status_code), (200, 200))
        self.assertIn("javascript", script.headers["content-type"])
        self.assertIn("text/css", style.headers["content-type"])

    def test_missing_asset_is_404(self):
        self.assertEqual(TestClient(self.app).get("/static/nothing.js").status_code, 404)

    def test_api_still_works_next_to_the_page(self):
        self.assertEqual(TestClient(self.app).get("/api/health").json(), {"status": "ok"})


class TestPageContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        cls.script = (FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
        cls.style = (FRONTEND_DIR / "style.css").read_text(encoding="utf-8")

    def test_no_inline_script_style_or_event_handlers(self):
        self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)", self.html))
        self.assertNotIn("<style", self.html)
        self.assertIsNone(re.search(r"\sstyle=", self.html))
        self.assertIsNone(re.search(r"\son[a-z]+=", self.html))

    def test_page_links_only_to_local_assets(self):
        for url in re.findall(r'(?:src|href)="([^"]+)"', self.html):
            with self.subTest(url=url):
                self.assertTrue(url.startswith("/static/"))
                self.assertTrue((FRONTEND_DIR / url.removeprefix("/static/")).is_file())

    def test_every_id_used_by_the_script_exists_in_the_page(self):
        used = set(re.findall(r'\$\("([\w-]+)"\)', self.script)) | set(DYNAMIC_IDS)
        defined = set(re.findall(r'\bid="([\w-]+)"', self.html))
        self.assertEqual(sorted(used - defined), [])

    def test_ids_in_the_page_are_unique(self):
        ids = re.findall(r'\bid="([\w-]+)"', self.html)
        self.assertEqual(len(ids), len(set(ids)))

    def test_script_never_writes_html(self):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML",
                          "document.write", "eval("):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.script)

    def test_script_does_no_sorting_or_searching_of_its_own(self):
        for forbidden in (".sort(", ".filter(", ".reduce("):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.script)

    def test_hidden_attribute_is_not_overridden_by_css(self):
        self.assertIn("[hidden]", self.style)


if __name__ == "__main__":
    unittest.main()