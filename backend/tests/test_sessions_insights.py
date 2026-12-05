import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.tests import dbtest
from backend.tests.base import PASSWORD, ApiTestCase, day


class TestSessions(ApiTestCase):
    def test_create_and_defaults(self):
        subject = self.subject()
        session = self.session(subject_id=subject["id"], objective="Chapter 4",
                               start_time="14:30", duration_minutes=90)
        self.assertEqual((session["status"], session["actual_minutes"]), ("planned", None))
        self.assertEqual((session["subject"]["name"], session["start_time"],
                          session["duration_minutes"]), ("Math", "14:30", 90))

    def test_validation(self):
        base = {"session_date": day(), "start_time": "09:00", "duration_minutes": 45}
        cases = [({"start_time": "25:00"}, "start_time"), ({"start_time": "9:00"}, "start_time"),
                 ({"session_date": "soon"}, "session_date"), ({"duration_minutes": 4}, "duration_minutes"),
                 ({"duration_minutes": 481}, "duration_minutes"),
                 ({"duration_minutes": "45"}, "duration_minutes"),
                 ({"objective": "x" * 301}, "objective"), ({"subject_id": 999}, "subject_id"),
                 ({"status": "completed"}, "status")]
        for override, field in cases:
            with self.subTest(override=override):
                response = self.alice.post("/api/sessions", json={**base, **override})
                self.assertIn(field, self.fields(response))
        for missing in base:
            body = {k: v for k, v in base.items() if k != missing}
            self.assertIn(missing, self.fields(self.alice.post("/api/sessions", json=body)))

    def test_list_filters_and_order(self):
        a = self.session(session_date=day(1), start_time="15:00")
        b = self.session(session_date=day(1), start_time="08:00")
        c = self.session(session_date=day(3))
        listing = self.alice.get("/api/sessions").json()
        self.assertEqual([s["id"] for s in listing], [b["id"], a["id"], c["id"]])
        window = self.alice.get("/api/sessions", params={"date_from": day(2), "date_to": day(4)})
        self.assertEqual([s["id"] for s in window.json()], [c["id"]])
        self.alice.patch(f"/api/sessions/{a['id']}", json={"status": "completed"})
        done = self.alice.get("/api/sessions", params={"status": "completed"}).json()
        self.assertEqual([s["id"] for s in done], [a["id"]])
        self.assertEqual(self.alice.get("/api/sessions", params={"status": "x"}).status_code, 422)
        self.assertEqual(self.alice.get("/api/sessions", params={"date_from": "x"}).status_code, 422)

    def test_complete_records_actual_minutes(self):
        session = self.session(duration_minutes=60)
        done = self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "completed"}).json()
        self.assertEqual((done["status"], done["actual_minutes"]), ("completed", 60))
        edited = self.alice.patch(f"/api/sessions/{session['id']}", json={"actual_minutes": 50}).json()
        self.assertEqual((edited["status"], edited["actual_minutes"]), ("completed", 50))
        reopened = self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "planned"}).json()
        self.assertEqual((reopened["status"], reopened["actual_minutes"]), ("planned", None))

    def test_complete_with_a_custom_duration(self):
        session = self.session(duration_minutes=60)
        done = self.alice.patch(f"/api/sessions/{session['id']}",
                                json={"status": "completed", "actual_minutes": 35}).json()
        self.assertEqual(done["actual_minutes"], 35)

    def test_reschedule(self):
        session = self.session()
        moved = self.alice.patch(f"/api/sessions/{session['id']}",
                                 json={"session_date": day(2), "start_time": "18:15",
                                       "duration_minutes": 30, "objective": "Revise"}).json()
        self.assertEqual((moved["session_date"], moved["start_time"], moved["duration_minutes"],
                          moved["objective"]), (day(2), "18:15", 30, "Revise"))

    def test_delete(self):
        session = self.session()
        self.assertEqual(self.alice.delete(f"/api/sessions/{session['id']}").status_code, 204)
        self.assertEqual(self.alice.get(f"/api/sessions/{session['id']}").status_code, 404)

    def test_users_cannot_touch_each_others_sessions(self):
        session = self.session()
        url = f"/api/sessions/{session['id']}"
        for response in (self.bob.get(url), self.bob.patch(url, json={"objective": "x"}),
                         self.bob.delete(url)):
            self.assertEqual(response.status_code, 404)
        self.assertEqual(self.bob.get("/api/sessions").json(), [])
        bobs = self.subject(self.bob, name="Secret")
        self.assertEqual(self.alice.patch(url, json={"subject_id": bobs["id"]}).status_code, 422)


class TestDashboard(ApiTestCase):
    def get(self, client=None, **params):
        params.setdefault("today", day())
        response = (client or self.alice).get("/api/dashboard", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_empty_account(self):
        data = self.get()
        self.assertEqual(data["totals"], {"open_tasks": 0, "completed_tasks": 0, "overdue_tasks": 0})
        self.assertEqual((data["today_tasks"], data["overdue_tasks"], data["upcoming_tasks"],
                          data["today_sessions"], data["subjects"]), ([], [], [], [], []))
        self.assertEqual((data["streak"], data["completed_this_week"],
                          data["study_minutes_this_week"]), (0, 0, 0))
        self.assertEqual(len(data["week"]), 7)
        self.assertEqual((data["week"][0]["date"], data["week"][-1]["date"]), (day(-6), day()))
        self.assertEqual(data["daily_goal_minutes"], 120)

    def test_sections(self):
        subject = self.subject()
        self.task(title="Today open", due_date=day(), subject_id=subject["id"])
        done = self.task(title="Today done", due_date=day())
        self.alice.patch(f"/api/tasks/{done['id']}", json={"completed": True, "completed_on": day()})
        self.task(title="Late", due_date=day(-2))
        self.task(title="Soon", due_date=day(3))
        self.task(title="Edge", due_date=day(7))
        self.task(title="Far", due_date=day(8))
        self.task(title="No date")
        self.session(session_date=day(), duration_minutes=30)
        self.session(session_date=day(1))
        data = self.get()
        self.assertEqual([t["title"] for t in data["today_tasks"]], ["Today open", "Today done"])
        self.assertEqual([t["title"] for t in data["overdue_tasks"]], ["Late"])
        self.assertEqual([t["title"] for t in data["upcoming_tasks"]], ["Soon", "Edge"])
        self.assertEqual(len(data["today_sessions"]), 1)
        self.assertEqual(data["totals"], {"open_tasks": 6, "completed_tasks": 1, "overdue_tasks": 1})

    def test_week_progress_goal_and_streak(self):
        for offset in (-2, -1, 0):
            task = self.task()
            self.alice.patch(f"/api/tasks/{task['id']}",
                             json={"completed": True, "completed_on": day(offset)})
        session = self.session(session_date=day(), duration_minutes=40)
        self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "completed"})
        planned = self.session(session_date=day(-1), duration_minutes=90)     # not completed
        self.assertTrue(planned)
        data = self.get()
        self.assertEqual(data["completed_this_week"], 3)
        self.assertEqual((data["study_minutes_today"], data["study_minutes_this_week"]), (40, 40))
        self.assertEqual(data["streak"], 3)
        self.assertEqual([d["tasks_completed"] for d in data["week"]][-3:], [1, 1, 1])

    def test_streak_survives_a_day_without_activity_yet(self):
        task = self.task()
        self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": True, "completed_on": day(-1)})
        self.assertEqual(self.get()["streak"], 1)
        self.assertEqual(self.get(today=day(2))["streak"], 0)

    def test_streak_counts_sessions_and_stops_at_a_gap(self):
        for offset in (-5, -4, -2):
            session = self.session(session_date=day(offset))
            self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "completed"})
        self.assertEqual(self.get(today=day(-4))["streak"], 2)
        self.assertEqual(self.get(today=day(-2))["streak"], 1)

    def test_subject_progress(self):
        subject = self.subject()
        done = self.task(subject_id=subject["id"])
        self.task(subject_id=subject["id"])
        self.alice.patch(f"/api/tasks/{done['id']}", json={"completed": True})
        entry = self.get()["subjects"][0]
        self.assertEqual((entry["name"], entry["completed_tasks"], entry["total_tasks"],
                          entry["progress"]), ("Math", 1, 2, 0.5))

    def test_isolated_per_user(self):
        self.task(title="Alice only", due_date=day())
        data = self.get(self.bob)
        self.assertEqual((data["today_tasks"], data["totals"]["open_tasks"]), ([], 0))

    def test_today_must_be_a_date(self):
        self.assertEqual(self.alice.get("/api/dashboard", params={"today": "now"}).status_code, 422)


class TestAnalytics(ApiTestCase):
    def get(self, days=30, **params):
        params.setdefault("today", day())
        response = self.alice.get("/api/analytics", params={"days": days, **params})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def finish_task(self, offset, **fields):
        task = self.task(**fields)
        self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": True,
                                                           "completed_on": day(offset)})

    def finish_session(self, offset, minutes, **fields):
        session = self.session(session_date=day(offset), duration_minutes=minutes, **fields)
        self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "completed"})

    def test_empty_account(self):
        data = self.get(7)
        self.assertEqual(data["range"], {"start": day(-6), "end": day(), "days": 7})
        self.assertEqual(len(data["daily"]), 7)
        self.assertEqual(data["summary"], {
            "tasks_completed": 0, "tasks_due": 0, "tasks_due_completed": 0,
            "completion_rate": None, "on_time_rate": None, "study_minutes": 0,
            "sessions_planned": 0, "sessions_completed": 0, "streak": 0})
        self.assertEqual(data["by_subject"], [])

    def test_summary_numbers(self):
        self.finish_task(-1, due_date=day(-1))          # on time
        self.finish_task(0, due_date=day(-3))           # late
        self.finish_task(0)                             # no due date
        self.task(due_date=day(-2))                     # due in range, still open
        self.finish_task(-40, due_date=day(-40))        # outside a 30 day range
        self.finish_session(-1, 60)
        self.finish_session(0, 30)
        self.session(session_date=day(-2))              # planned only
        data = self.get(30)["summary"]
        self.assertEqual((data["tasks_completed"], data["tasks_due"], data["tasks_due_completed"]),
                         (3, 3, 2))
        self.assertEqual(data["completion_rate"], round(2 / 3, 4))
        self.assertEqual(data["on_time_rate"], 0.5)
        self.assertEqual((data["study_minutes"], data["sessions_planned"],
                          data["sessions_completed"]), (90, 3, 2))

    def test_range_changes_the_window(self):
        self.finish_session(-10, 60)
        self.assertEqual(self.get(7)["summary"]["study_minutes"], 0)
        self.assertEqual(self.get(30)["summary"]["study_minutes"], 60)

    def test_daily_series_is_filled_with_zeros(self):
        self.finish_session(-2, 45)
        daily = self.get(7)["daily"]
        self.assertEqual([d["study_minutes"] for d in daily], [0, 0, 0, 0, 45, 0, 0])
        self.assertEqual([d["date"] for d in daily][0], day(-6))

    def test_by_subject(self):
        math = self.subject(name="Math")
        art = self.subject(name="Art")
        self.finish_task(0, subject_id=math["id"])
        self.task(subject_id=math["id"])
        self.finish_session(-1, 60, subject_id=math["id"])
        self.finish_session(-1, 20)                      # no subject
        rows = {r["name"]: r for r in self.get()["by_subject"]}
        self.assertEqual((rows["Math"]["study_minutes"], rows["Math"]["tasks_completed"],
                          rows["Math"]["total_tasks"], rows["Math"]["completed_tasks"]),
                         (60, 1, 2, 1))
        self.assertEqual(rows["Art"]["study_minutes"], 0)
        self.assertEqual((rows["No subject"]["study_minutes"], rows["No subject"]["id"]), (20, None))
        self.assertTrue(art)

    def test_invalid_range(self):
        for days in (0, 6, 366, "x"):
            with self.subTest(days=days):
                self.assertEqual(self.alice.get("/api/analytics", params={"days": days}).status_code, 422)

    def test_deleted_tasks_are_ignored(self):
        task = self.task(due_date=day(-1))
        self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": True, "completed_on": day()})
        self.alice.delete(f"/api/tasks/{task['id']}")
        self.assertEqual(self.get()["summary"]["tasks_completed"], 0)

    def test_isolated_per_user(self):
        self.finish_session(0, 60)
        other = self.bob.get("/api/analytics", params={"today": day()}).json()
        self.assertEqual(other["summary"]["study_minutes"], 0)


class TestExportAndFrontend(ApiTestCase):
    def test_export_contains_only_the_users_own_data(self):
        subject = self.subject()
        self.task(title="Mine", subject_id=subject["id"])
        gone = self.task(title="Deleted")
        self.alice.delete(f"/api/tasks/{gone['id']}")
        self.session()
        self.task(self.bob, title="Bob's")
        response = self.alice.get("/api/export")
        self.assertIn("attachment", response.headers["content-disposition"])
        data = response.json()
        self.assertEqual(data["user"]["username"], "alice")
        self.assertEqual([t["title"] for t in data["tasks"]], ["Mine"])
        self.assertEqual((len(data["subjects"]), len(data["study_sessions"])), (1, 1))
        self.assertNotIn("password", response.text)

    def test_health_and_security_headers(self):
        response = self.anonymous().get("/api/health")
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])

    def test_unknown_api_route_is_a_json_404(self):
        response = self.anonymous().get("/api/nothing-here")
        self.assertEqual((response.status_code, response.json()["error"]["code"]), (404, "not_found"))

    def test_broken_json_is_a_validation_error(self):
        response = self.alice.post("/api/tasks", content="not json",
                                   headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "validation_error")


class TestServingTheFrontend(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        root = Path(self._folder.name)
        dist = root / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<html>app shell</html>")
        (dist / "assets" / "app.js").write_text("console.log(1)")
        (dist / "favicon.svg").write_text("<svg/>")
        (root / "secret.txt").write_text("secret")
        url = dbtest.reset_database()
        app = create_app(Settings(database_url=url, frontend_dir=str(dist),
                                  password_iterations=1000, db_pool_max=2))
        self.addCleanup(app.state.pool.close)
        self.client = TestClient(app)

    def tearDown(self):
        self._folder.cleanup()

    def test_index_assets_and_client_side_routes(self):
        self.assertIn("app shell", self.client.get("/").text)
        self.assertIn("app shell", self.client.get("/tasks").text)
        self.assertIn("app shell", self.client.get("/subjects/3").text)
        self.assertEqual(self.client.get("/assets/app.js").text, "console.log(1)")
        self.assertEqual(self.client.get("/favicon.svg").text, "<svg/>")

    def test_api_paths_never_fall_back_to_the_page(self):
        response = self.client.get("/api/unknown")
        self.assertEqual((response.status_code, response.json()["error"]["code"]), (404, "not_found"))
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})

    def test_cannot_read_files_outside_the_frontend_folder(self):
        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt"):
            with self.subTest(path=path):
                self.assertNotIn("secret", self.client.get(path).text)


if __name__ == "__main__":
    unittest.main()
