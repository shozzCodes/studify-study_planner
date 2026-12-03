import unittest

from backend.tests.base import ApiTestCase, day


class TestSubjects(ApiTestCase):
    def test_create_and_list(self):
        created = self.subject(name="  Physics ", description="Mechanics", color="teal")
        self.assertEqual((created["name"], created["color"]), ("Physics", "teal"))
        self.assertEqual(created["stats"]["total_tasks"], 0)
        self.subject(name="Biology")
        names = [s["name"] for s in self.alice.get("/api/subjects").json()]
        self.assertEqual(names, ["Biology", "Physics"])

    def test_validation(self):
        for payload in ({"name": ""}, {"name": "x" * 61}, {"name": "A", "color": "red"},
                        {"name": "A", "description": "x" * 501}, {}):
            with self.subTest(payload=payload):
                self.assertEqual(self.alice.post("/api/subjects", json=payload).status_code, 422)

    def test_name_must_be_unique_per_user_ignoring_case(self):
        self.subject(name="Math")
        response = self.alice.post("/api/subjects", json={"name": "MATH"})
        self.assertIn("name", self.fields(response, 409))
        self.subject(self.bob, name="Math")                 # another user may reuse it

    def test_rename_to_existing_name_conflicts(self):
        self.subject(name="Math")
        other = self.subject(name="Art")
        response = self.alice.patch(f"/api/subjects/{other['id']}", json={"name": "math"})
        self.assertEqual(response.status_code, 409)

    def test_update(self):
        subject = self.subject()
        response = self.alice.patch(f"/api/subjects/{subject['id']}",
                                    json={"name": "Maths", "color": "rose"})
        self.assertEqual((response.json()["name"], response.json()["color"],
                          response.json()["description"]), ("Maths", "rose", ""))
        self.assertEqual(self.alice.patch(f"/api/subjects/{subject['id']}",
                                          json={"name": None}).status_code, 422)

    def test_stats_follow_tasks_and_sessions(self):
        subject = self.subject()
        done = self.task(subject_id=subject["id"])
        self.task(subject_id=subject["id"])
        self.alice.patch(f"/api/tasks/{done['id']}", json={"completed": True})
        session = self.session(subject_id=subject["id"], duration_minutes=60)
        self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "completed"})
        self.session(subject_id=subject["id"])
        stats = self.alice.get(f"/api/subjects/{subject['id']}").json()["stats"]
        self.assertEqual(stats, {"open_tasks": 1, "completed_tasks": 1, "total_tasks": 2,
                                 "progress": 0.5, "study_minutes": 60,
                                 "sessions_completed": 1, "sessions_planned": 1})

    def test_deleted_tasks_do_not_count(self):
        subject = self.subject()
        task = self.task(subject_id=subject["id"])
        self.alice.delete(f"/api/tasks/{task['id']}")
        self.assertEqual(self.alice.get(f"/api/subjects/{subject['id']}").json()
                         ["stats"]["total_tasks"], 0)

    def test_deleting_a_subject_keeps_its_tasks_and_sessions(self):
        subject = self.subject()
        task = self.task(subject_id=subject["id"])
        session = self.session(subject_id=subject["id"])
        self.assertEqual(self.alice.delete(f"/api/subjects/{subject['id']}").status_code, 204)
        self.assertEqual(self.alice.get(f"/api/subjects/{subject['id']}").status_code, 404)
        kept = self.alice.get(f"/api/tasks/{task['id']}").json()
        self.assertEqual((kept["subject_id"], kept["subject"]), (None, None))
        self.assertIsNone(self.alice.get(f"/api/sessions/{session['id']}").json()["subject_id"])

    def test_users_cannot_reach_each_others_subjects(self):
        subject = self.subject()
        url = f"/api/subjects/{subject['id']}"
        self.assertEqual(self.bob.get(url).status_code, 404)
        self.assertEqual(self.bob.patch(url, json={"name": "x"}).status_code, 404)
        self.assertEqual(self.bob.delete(url).status_code, 404)
        self.assertEqual(self.bob.get("/api/subjects").json(), [])


class TestTaskCrud(ApiTestCase):
    def test_create_with_defaults(self):
        task = self.task(title="  Read chapter  ")
        self.assertEqual(task["title"], "Read chapter")
        self.assertEqual((task["priority"], task["category"], task["description"]),
                         ("medium", "homework", ""))
        self.assertEqual((task["due_date"], task["subject"], task["completed"]),
                         (None, None, False))
        self.assertEqual(set(task), {"id", "title", "description", "priority", "category",
                                     "due_date", "subject_id", "subject", "completed",
                                     "completed_on", "created_at"})

    def test_create_with_everything(self):
        subject = self.subject(color="violet")
        task = self.task(description="Chapters 1-3", priority="high", category="exam",
                         due_date=day(3), subject_id=subject["id"])
        self.assertEqual(task["subject"], {"id": subject["id"], "name": "Math",
                                           "color": "violet"})
        self.assertEqual((task["priority"], task["category"], task["due_date"]),
                         ("high", "exam", day(3)))

    def test_validation(self):
        cases = [({"title": ""}, "title"), ({"title": "   "}, "title"),
                 ({"title": "x" * 201}, "title"), ({}, "title"),
                 ({"title": "T", "priority": "urgent"}, "priority"),
                 ({"title": "T", "priority": 3}, "priority"),
                 ({"title": "T", "category": "fun"}, "category"),
                 ({"title": "T", "due_date": "2027-02-30"}, "due_date"),
                 ({"title": "T", "due_date": "15/01/2027"}, "due_date"),
                 ({"title": "T", "due_date": "20270115"}, "due_date"),
                 ({"title": "T", "description": "x" * 2001}, "description"),
                 ({"title": "T", "subject_id": "1"}, "subject_id"),
                 ({"title": "T", "user_id": 2}, "user_id"),
                 ({"title": "T", "completed_on": day()}, "completed_on")]
        for payload, field in cases:
            with self.subTest(payload=payload):
                self.assertIn(field, self.fields(self.alice.post("/api/tasks", json=payload)))
        self.assertEqual(self.alice.get("/api/tasks").json(), [])

    def test_cannot_use_another_users_subject(self):
        bobs = self.subject(self.bob, name="Secret")
        response = self.alice.post("/api/tasks", json={"title": "T", "subject_id": bobs["id"]})
        self.assertIn("subject_id", self.fields(response))
        self.assertEqual(self.alice.post("/api/tasks",
                                         json={"title": "T", "subject_id": 999}).status_code, 422)

    def test_get_and_missing(self):
        task = self.task()
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), task)
        missing = self.alice.get("/api/tasks/999")
        self.assertEqual((missing.status_code, missing.json()["error"]["code"]),
                         (404, "not_found"))
        self.assertEqual(self.alice.get("/api/tasks/abc").status_code, 422)

    def test_edit(self):
        subject = self.subject()
        task = self.task(title="Old", due_date=day(2))
        response = self.alice.patch(f"/api/tasks/{task['id']}", json={
            "title": "New", "priority": "low", "subject_id": subject["id"], "due_date": None})
        edited = response.json()
        self.assertEqual((edited["title"], edited["priority"], edited["due_date"]),
                         ("New", "low", None))
        self.assertEqual(edited["subject"]["name"], "Math")
        unassigned = self.alice.patch(f"/api/tasks/{task['id']}", json={"subject_id": None})
        self.assertIsNone(unassigned.json()["subject"])

    def test_invalid_edit_changes_nothing(self):
        task = self.task(title="Old")
        for payload in ({"title": None}, {"priority": "x"}, {"due_date": "bad"},
                        {"subject_id": 999}, {"user_id": 5}, {"id": 5}):
            with self.subTest(payload=payload):
                self.assertEqual(self.alice.patch(f"/api/tasks/{task['id']}",
                                                  json=payload).status_code, 422)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").json(), task)

    def test_empty_edit_is_a_no_op(self):
        task = self.task()
        self.assertEqual(self.alice.patch(f"/api/tasks/{task['id']}", json={}).json(), task)

    def test_complete_and_reopen(self):
        task = self.task()
        done = self.alice.patch(f"/api/tasks/{task['id']}",
                                json={"completed": True, "completed_on": "2026-12-01"}).json()
        self.assertEqual((done["completed"], done["completed_on"]), (True, "2026-12-01"))
        again = self.alice.patch(f"/api/tasks/{task['id']}",
                                 json={"completed": True, "completed_on": "2026-12-09"}).json()
        self.assertEqual(again["completed_on"], "2026-12-01")      # first date is kept
        reopened = self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": False}).json()
        self.assertEqual((reopened["completed"], reopened["completed_on"]), (False, None))

    def test_complete_without_a_date_uses_the_server_date(self):
        task = self.task()
        done = self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": True}).json()
        self.assertEqual(len(done["completed_on"]), 10)

    def test_delete_and_restore_keep_the_same_task(self):
        subject = self.subject()
        task = self.task(title="Keep me", priority="high", due_date=day(4),
                         subject_id=subject["id"])
        self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": True})
        before = self.alice.get(f"/api/tasks/{task['id']}").json()
        self.assertEqual(self.alice.delete(f"/api/tasks/{task['id']}").status_code, 204)
        self.assertEqual(self.alice.get(f"/api/tasks/{task['id']}").status_code, 404)
        self.assertEqual(self.alice.get("/api/tasks").json(), [])
        restored = self.alice.post(f"/api/tasks/{task['id']}/restore")
        self.assertEqual((restored.status_code, restored.json()), (200, before))
        self.assertEqual(len(self.alice.get("/api/tasks").json()), 1)

    def test_deleting_twice_or_restoring_a_live_task(self):
        task = self.task()
        self.alice.delete(f"/api/tasks/{task['id']}")
        self.assertEqual(self.alice.delete(f"/api/tasks/{task['id']}").status_code, 404)
        self.alice.post(f"/api/tasks/{task['id']}/restore")
        self.assertEqual(self.alice.post(f"/api/tasks/{task['id']}/restore").status_code, 200)

    def test_old_deleted_tasks_are_purged(self):
        from backend.db import connect
        old = self.task(title="Old")
        self.alice.delete(f"/api/tasks/{old['id']}")
        conn = connect(self.settings.database_path)
        conn.execute("UPDATE tasks SET deleted_at = '2000-01-01T00:00:00+00:00'")
        conn.commit()
        conn.close()
        self.alice.delete(f"/api/tasks/{self.task(title='New')['id']}")     # triggers the purge
        self.assertEqual(self.alice.post(f"/api/tasks/{old['id']}/restore").status_code, 404)

    def test_users_cannot_touch_each_others_tasks(self):
        task = self.task(title="Private")
        url = f"/api/tasks/{task['id']}"
        for response in (self.bob.get(url), self.bob.patch(url, json={"title": "Hacked"}),
                         self.bob.delete(url), self.bob.post(url + "/restore")):
            self.assertEqual(response.status_code, 404)
        self.assertEqual(self.bob.get("/api/tasks").json(), [])
        self.assertEqual(self.alice.get(url).json()["title"], "Private")

    def test_ids_are_never_reused(self):
        first = self.task()
        self.alice.delete(f"/api/tasks/{first['id']}")
        self.assertGreater(self.task()["id"], first["id"])


class TestTaskListing(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.math = self.subject(name="Math")
        self.art = self.subject(name="Art")
        self.task(title="Algebra", priority="high", category="homework", due_date=day(5),
                  subject_id=self.math["id"])
        self.task(title="Poster", priority="low", category="project", due_date=day(2),
                  subject_id=self.art["id"], description="Draw 100% of it")
        self.task(title="Exam prep", priority="high", category="exam", due_date=day(5),
                  subject_id=self.math["id"])
        self.task(title="Old essay", priority="medium", due_date=day(-3))
        self.task(title="Someday", priority="medium")
        done = self.task(title="Finished", due_date=day(-1))
        self.alice.patch(f"/api/tasks/{done['id']}", json={"completed": True, "completed_on": day()})

    def get(self, **params):
        params.setdefault("today", day())
        return self.alice.get("/api/tasks", params=params)

    def test_default_order_is_due_date_then_priority_with_no_date_last(self):
        self.assertEqual(self.titles(self.get()),
                         ["Old essay", "Finished", "Poster", "Algebra", "Exam prep", "Someday"])

    def test_sort_options(self):
        self.assertEqual(self.titles(self.get(sort="due_date", order="desc")),
                         ["Algebra", "Exam prep", "Poster", "Finished", "Old essay", "Someday"])
        self.assertEqual(self.titles(self.get(sort="priority", order="desc"))[:2],
                         ["Algebra", "Exam prep"])
        self.assertEqual(self.titles(self.get(sort="title")),
                         ["Algebra", "Exam prep", "Finished", "Old essay", "Poster", "Someday"])
        self.assertEqual(self.titles(self.get(sort="created", order="desc"))[0], "Finished")
        self.assertEqual(self.titles(self.get(sort="created"))[0], "Algebra")

    def test_status_filters(self):
        self.assertEqual(self.titles(self.get(status="completed")), ["Finished"])
        self.assertEqual(len(self.titles(self.get(status="open"))), 5)
        self.assertEqual(self.titles(self.get(status="overdue")), ["Old essay"])

    def test_overdue_uses_the_given_today(self):
        self.assertEqual(self.titles(self.get(status="overdue", today=day(3))),
                         ["Old essay", "Poster"])
        self.assertEqual(self.titles(self.get(status="overdue", today=day(-10))), [])

    def test_due_today_is_not_overdue(self):
        self.task(title="Due today", due_date=day())
        self.assertNotIn("Due today", self.titles(self.get(status="overdue")))

    def test_filters(self):
        self.assertEqual(self.titles(self.get(subject_id=self.math["id"])),
                         ["Algebra", "Exam prep"])
        self.assertEqual(self.titles(self.get(subject_id="none")),
                         ["Old essay", "Finished", "Someday"])
        self.assertEqual(self.titles(self.get(priority="low")), ["Poster"])
        self.assertEqual(self.titles(self.get(category="exam")), ["Exam prep"])
        self.assertEqual(self.titles(self.get(due_from=day(2), due_to=day(5))),
                         ["Poster", "Algebra", "Exam prep"])
        self.assertEqual(self.titles(self.get(priority="high", status="open",
                                              subject_id=self.math["id"])),
                         ["Algebra", "Exam prep"])

    def test_search_is_case_insensitive_and_checks_description(self):
        self.assertEqual(self.titles(self.get(q="ALGEBRA")), ["Algebra"])
        self.assertEqual(self.titles(self.get(q="draw")), ["Poster"])
        self.assertEqual(self.titles(self.get(q="nothing")), [])

    def test_search_treats_wildcards_as_plain_text(self):
        self.assertEqual(self.titles(self.get(q="100%")), ["Poster"])
        self.assertEqual(self.titles(self.get(q="%")), ["Poster"])
        self.assertEqual(self.titles(self.get(q="_")), [])

    def test_invalid_parameters(self):
        for params in ({"status": "later"}, {"sort": "color"}, {"order": "up"},
                       {"priority": "urgent"}, {"category": "fun"}, {"due_from": "x"},
                       {"due_to": "2027-13-01"}, {"today": "yesterday"},
                       {"subject_id": "abc"}, {"q": "x" * 101}):
            with self.subTest(params=params):
                self.assertEqual(self.get(**params).status_code, 422)

    def test_other_users_tasks_never_appear(self):
        self.task(self.bob, title="Bob's")
        self.assertNotIn("Bob's", self.titles(self.get()))
        self.assertEqual(self.titles(self.bob.get("/api/tasks")), ["Bob's"])

    def test_deleted_tasks_are_hidden(self):
        victim = self.alice.get("/api/tasks", params={"q": "Poster"}).json()[0]
        self.alice.delete(f"/api/tasks/{victim['id']}")
        self.assertNotIn("Poster", self.titles(self.get()))


if __name__ == "__main__":
    unittest.main()
