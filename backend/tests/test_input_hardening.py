"""Input PostgreSQL cannot store, or that is unusually large, must give a clean 4xx, never a 500."""
import json
import unittest

from backend.tests.base import PASSWORD, ApiTestCase, day

NUL = "bad\x00text"


def raw(client, method, path, body):
    """Send raw JSON text (so we can include escapes Python's own encoder would refuse)."""
    return client.request(method, path, content=body, headers={"Content-Type": "application/json"})


class TestForbiddenCharacters(ApiTestCase):
    def test_nul_characters_are_refused_in_every_text_field(self):
        task = self.task()
        subject = self.subject()
        session = self.session()
        cases = [
            ("POST", "/api/tasks", {"title": NUL}, "title"),
            ("POST", "/api/tasks", {"title": "ok", "description": NUL}, "description"),
            ("PATCH", f"/api/tasks/{task['id']}", {"title": NUL}, "title"),
            ("POST", "/api/subjects", {"name": NUL}, "name"),
            ("POST", "/api/subjects", {"name": "Fine", "description": NUL}, "description"),
            ("PATCH", f"/api/subjects/{subject['id']}", {"name": NUL}, "name"),
            ("POST", "/api/sessions", {"session_date": day(), "start_time": "09:00",
                                       "duration_minutes": 30, "actual_minutes": 30,
                                       "objective": NUL}, "objective"),
            ("PATCH", f"/api/sessions/{session['id']}", {"objective": NUL}, "objective"),
            ("PATCH", "/api/settings", {"display_name": NUL}, "display_name"),
        ]
        for method, path, body, field in cases:
            with self.subTest(route=f"{method} {path}", field=field):
                response = self.alice.request(method, path, json=body)
                self.assertIn(field, self.fields(response))

    def test_lone_surrogates_are_refused(self):
        response = raw(self.alice, "POST", "/api/tasks", '{"title": "bad\\ud800title"}')
        self.assertIn("title", self.fields(response))
        response = raw(self.alice, "POST", "/api/subjects", '{"name": "x\\udfffy"}')
        self.assertIn("name", self.fields(response))

    def test_passwords_and_usernames_are_checked_too(self):
        anon = self.anonymous()
        bad = ["password\x00123", raw_surrogate := "password\\ud800123"]
        self.assertIn("password", self.fields(anon.post(
            "/api/auth/register", json={"username": "nulpass", "password": bad[0]})))
        self.assertIn("password", self.fields(raw(
            anon, "POST", "/api/auth/register",
            '{"username": "surrogate", "password": "' + raw_surrogate + '"}')))
        self.assertEqual(raw(anon, "POST", "/api/auth/login",
                             '{"username": "alice", "password": "x\\ud800y"}').status_code, 422)
        self.assertEqual(anon.post("/api/auth/login",
                                   json={"username": "ali\x00ce", "password": PASSWORD}).status_code, 422)
        self.assertIn("new_password", self.fields(self.alice.post(
            "/api/auth/change-password", json={"current_password": PASSWORD, "new_password": bad[0]})))

    def test_search_text_is_checked(self):
        self.assertIn("q", self.fields(self.alice.get("/api/tasks", params={"q": "a\x00b"})))

    def test_nothing_was_saved_by_the_refused_requests(self):
        self.alice.post("/api/tasks", json={"title": NUL})
        raw(self.alice, "POST", "/api/tasks", '{"title": "x\\ud800"}')
        self.assertEqual(self.alice.get("/api/tasks").json(), [])

    def test_ordinary_unicode_is_stored_and_returned(self):
        title = "Étude de caractères: 日本語 العربية 🎓"
        task = self.task(title=title)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json()["title"], title)
        found = self.alice.get("/api/tasks", params={"q": "日本語"}).json()
        self.assertEqual([t["title"] for t in found], [title])


class TestHugeNumbers(ApiTestCase):
    HUGE = 99999999999999999999999

    def test_huge_ids_in_urls_are_just_not_found(self):
        for path in (f"/api/tasks/{self.HUGE}", f"/api/subjects/{self.HUGE}",
                     f"/api/sessions/{self.HUGE}"):
            with self.subTest(path=path):
                self.assertEqual(self.alice.get(path).status_code, 404)
                self.assertEqual(self.alice.delete(path).status_code, 404)
        self.assertEqual(self.alice.post(f"/api/tasks/{self.HUGE}/restore").status_code, 404)

    def test_huge_subject_ids_in_bodies_are_validation_errors(self):
        self.assertIn("subject_id", self.fields(raw(
            self.alice, "POST", "/api/tasks", json.dumps({"title": "T", "subject_id": self.HUGE}))))
        self.assertIn("subject_id", self.fields(raw(
            self.alice, "POST", "/api/sessions", json.dumps({
                "session_date": day(), "start_time": "09:00", "duration_minutes": 30,
                "actual_minutes": 30, "subject_id": self.HUGE}))))

    def test_huge_filter_values_return_empty_lists(self):
        self.assertEqual(self.alice.get("/api/tasks", params={"subject_id": str(self.HUGE)}).json(), [])
        self.assertEqual(self.alice.get("/api/sessions", params={"subject_id": str(self.HUGE)}).json(), [])


class TestSubjectRace(ApiTestCase):
    def test_a_subject_deleted_between_check_and_save_is_a_validation_error(self):
        """The foreign key protects us even when the subject disappears at the last moment."""
        from backend.repos import subjects as subject_repo
        subject = self.subject()
        original = subject_repo.ensure_owned
        subject_repo.ensure_owned = lambda *a, **k: self.alice.delete(f"/api/subjects/{subject['id']}")
        try:
            response = self.alice.post("/api/tasks", json={"title": "T", "subject_id": subject["id"]})
        finally:
            subject_repo.ensure_owned = original
        self.assertEqual(response.status_code, 422)
        self.assertIn("subject_id", response.json()["error"]["fields"])


if __name__ == "__main__":
    unittest.main()
