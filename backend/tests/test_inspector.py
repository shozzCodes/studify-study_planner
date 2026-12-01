import math
import unittest
from datetime import datetime

from backend.services.planner import NothingToUndoError
from backend.tests.test_api import ApiTestCase
from backend.tests.test_planner import PlannerTestCase, day


class TestActivity(PlannerTestCase):
    def actions(self, user=None):
        return [e["action"] for e in self.planner.activity(user or self.alice)]

    def test_actions_are_logged_newest_first(self):
        task = self.add(title="A")
        self.planner.edit_task(self.alice, task.id, title="B")
        self.planner.complete_task(self.alice, task.id)
        self.planner.delete_task(self.alice, task.id)
        self.assertEqual(self.actions(), ["delete", "complete", "edit", "add"])
        newest = self.planner.activity(self.alice)[0]
        self.assertEqual((newest["task_id"], newest["title"]), (task.id, "B"))
        datetime.fromisoformat(newest["when"])           # a valid timestamp

    def test_undo_and_redo_are_logged(self):
        self.add()
        self.planner.undo(self.alice)
        self.planner.redo(self.alice)
        self.assertEqual(self.actions(), ["redo add", "undo add", "add"])

    def test_failed_and_unchanged_actions_are_not_logged(self):
        task = self.add(title="Same")
        for call in (lambda: self.add(priority=99),
                     lambda: self.planner.edit_task(self.alice, task.id, priority=99),
                     lambda: self.planner.delete_task(self.alice, 999)):
            with self.assertRaises(Exception):
                call()
        self.planner.edit_task(self.alice, task.id, title="Same")
        self.assertEqual(self.actions(), ["add"])

    def test_log_is_capped_at_twenty_and_drops_the_oldest(self):
        for i in range(25):
            self.add(title=f"t{i}")
        entries = self.planner.activity(self.alice)
        self.assertEqual(len(entries), 20)
        self.assertEqual((entries[0]["title"], entries[-1]["title"]), ("t24", "t5"))

    def test_log_is_per_user_and_not_kept_across_restart(self):
        self.add(self.alice)
        self.assertEqual(self.actions(self.bob), [])
        self.assertEqual(self.new_planner().activity(self.alice), [])

    def test_returned_entries_are_copies(self):
        self.add()
        self.planner.activity(self.alice)[0]["title"] = "Hacked"
        self.assertEqual(self.planner.activity(self.alice)[0]["title"], "Task")


class TestInspect(PlannerTestCase):
    def test_empty_workspace(self):
        state = self.planner.inspect(self.bob)
        self.assertEqual(state["array"], {"size": 0, "capacity": 4, "resize_count": 0})
        self.assertEqual((state["id_index"]["size"], state["id_index"]["capacity"]), (0, 8))
        self.assertEqual((state["undo_stack"], state["redo_stack"], state["last_operation"]),
                         ([], [], None))

    def test_structures_reflect_the_tasks(self):
        first = self.add(subject="Math")
        self.add(subject="MATH")
        third = self.add(subject="Physics")
        state = self.planner.inspect(self.alice)
        self.assertEqual(state["array"]["size"], 3)
        self.assertEqual(state["id_index"]["size"], 3)
        stored_ids = sorted(i for bucket in state["id_index"]["buckets"] for i in bucket)
        self.assertEqual(stored_ids, [first.id, first.id + 1, third.id])
        self.assertEqual(state["subject_index"]["size"], 2)
        keys = sorted(k for bucket in state["subject_index"]["buckets"] for k in bucket)
        self.assertEqual(keys, ["math", "physics"])
        self.assertEqual(state["undo_stack"][0]["action"], "add")

    def test_array_growth_is_visible(self):
        for _ in range(5):
            self.add()
        array = self.planner.inspect(self.alice)["array"]
        self.assertEqual((array["capacity"], array["resize_count"]), (8, 1))

    def test_stack_summaries_are_top_first(self):
        task = self.add(title="One")
        self.planner.edit_task(self.alice, task.id, title="Two")
        self.planner.undo(self.alice)
        state = self.planner.inspect(self.alice)
        self.assertEqual([r["action"] for r in state["undo_stack"]], ["add"])
        self.assertEqual([(r["action"], r["title"]) for r in state["redo_stack"]],
                         [("edit", "One")])

    def test_sort_comparisons_are_reported(self):
        for i in range(8):
            self.add(deadline=day(20 - i))
        self.planner.list_tasks(self.alice, sort="deadline")
        op = self.planner.inspect(self.alice)["last_operation"]
        self.assertEqual((op["name"], op["results"], op["total_tasks"]), ("merge sort", 8, 8))
        self.assertTrue(0 < op["comparisons"] <= 8 * 3)

    def test_list_without_sorting_reports_zero_comparisons(self):
        self.add()
        self.planner.list_tasks(self.alice)
        op = self.planner.inspect(self.alice)["last_operation"]
        self.assertEqual((op["name"], op["comparisons"]), ("list (no sorting)", 0))

    def test_linear_search_examines_every_task(self):
        for i in range(10):
            self.add(title=f"t{i}")
        self.planner.search(self.alice, "t3")
        op = self.planner.inspect(self.alice)["last_operation"]
        self.assertEqual((op["name"], op["comparisons"], op["results"]),
                         ("keyword search (linear)", 10, 1))

    def test_binary_search_beats_a_linear_scan(self):
        for i in range(64):
            self.add(deadline=day(1 + i % 28))
        self.planner.due_between(self.alice, day(5), day(9))
        op = self.planner.inspect(self.alice)["last_operation"]
        self.assertEqual(op["name"], "date range (binary search)")
        self.assertEqual(op["total_tasks"], 64)
        self.assertLessEqual(op["comparisons"], 2 * math.ceil(math.log2(65)))
        self.assertLess(op["comparisons"], op["total_tasks"])

    def test_study_next_is_reported(self):
        for i in range(6):
            self.add(deadline=day(10 - i))
        self.planner.study_next(self.alice, 3)
        op = self.planner.inspect(self.alice)["last_operation"]
        self.assertEqual((op["name"], op["results"]), ("study next (filter + merge sort)", 3))
        self.assertGreater(op["comparisons"], 6)

    def test_failed_query_keeps_the_previous_report(self):
        self.add()
        self.planner.list_tasks(self.alice, sort="deadline")
        with self.assertRaises(ValueError):
            self.planner.search(self.alice, "  ")
        self.assertEqual(self.planner.inspect(self.alice)["last_operation"]["name"],
                         "merge sort")

    def test_inspect_returns_independent_copies(self):
        self.add()
        self.planner.list_tasks(self.alice, sort="deadline")
        state = self.planner.inspect(self.alice)
        state["array"]["size"] = 99
        state["last_operation"]["comparisons"] = 99
        again = self.planner.inspect(self.alice)
        self.assertEqual(again["array"]["size"], 1)
        self.assertNotEqual(again["last_operation"]["comparisons"], 99)


class TestSampleData(PlannerTestCase):
    def test_creates_saved_tasks_with_overdue_upcoming_and_shared_deadlines(self):
        created = self.planner.add_sample_tasks(self.alice, 20)
        self.assertEqual(len(created), 20)
        self.assertEqual(len({t.id for t in created}), 20)
        self.assertEqual(len(self.repo.load_all(self.alice)), 20)
        deadlines = [t.deadline for t in created]
        self.assertTrue(any(d < self.TODAY for d in deadlines))
        self.assertTrue(any(d > self.TODAY for d in deadlines))
        self.assertLess(len(set(deadlines)), 20)
        self.assertEqual(len({t.subject_key for t in created}), 5)

    def test_history_is_cleared_and_one_entry_logged(self):
        self.add(title="Before")
        self.planner.add_sample_tasks(self.alice, 5)
        with self.assertRaises(NothingToUndoError):
            self.planner.undo(self.alice)
        entries = self.planner.activity(self.alice)
        self.assertEqual([e["action"] for e in entries], ["seed"])
        self.assertEqual(len(self.planner.list_tasks(self.alice)), 6)

    def test_can_seed_twice(self):
        self.planner.add_sample_tasks(self.alice, 20)
        self.planner.add_sample_tasks(self.alice, 20)
        self.assertEqual(len(self.planner.list_tasks(self.alice)), 40)

    def test_invalid_counts(self):
        for bad in (0, 51, -1, True, "5", 2.5, None):
            with self.subTest(count=bad):
                with self.assertRaises(ValueError):
                    self.planner.add_sample_tasks(self.alice, bad)
        self.assertEqual(self.planner.list_tasks(self.alice), [])

    def test_other_users_are_untouched(self):
        self.planner.add_sample_tasks(self.alice, 5)
        self.assertEqual(self.planner.list_tasks(self.bob), [])


class TestInspectorApi(ApiTestCase):
    def test_routes_need_a_session(self):
        from fastapi.testclient import TestClient
        anonymous = TestClient(self.app)
        for method, path in (("GET", "/api/activity"), ("GET", "/api/inspector"),
                             ("POST", "/api/sample-data")):
            with self.subTest(route=path):
                self.assertEqual(anonymous.request(method, path).status_code, 401)

    def test_activity(self):
        task = self.add(self.alice, title="A")
        self.alice.delete(f"/api/tasks/{task['id']}")
        entries = self.alice.get("/api/activity").json()
        self.assertEqual([e["action"] for e in entries], ["delete", "add"])
        self.assertEqual(set(entries[0]), {"when", "action", "task_id", "title"})
        self.assertEqual(self.bob.get("/api/activity").json(), [])

    def test_inspector(self):
        self.add(self.alice)
        self.alice.get("/api/tasks?sort=deadline")
        state = self.alice.get("/api/inspector").json()
        self.assertEqual(set(state), {"array", "id_index", "subject_index", "undo_stack",
                                      "redo_stack", "last_operation"})
        self.assertEqual(state["array"]["size"], 1)
        self.assertEqual(state["last_operation"]["name"], "merge sort")
        self.assertEqual(self.bob.get("/api/inspector").json()["array"]["size"], 0)

    def test_sample_data(self):
        response = self.alice.post("/api/sample-data")
        self.assertEqual((response.status_code, response.json()), (201, {"added": 20}))
        self.assertEqual(len(self.alice.get("/api/tasks").json()), 20)
        self.assertEqual(self.alice.get("/api/inspector").json()["array"]["size"], 20)
        self.assertEqual(self.alice.post("/api/undo").status_code, 409)
        self.assertEqual(self.alice.post("/api/sample-data?count=5").json(), {"added": 5})
        self.assertEqual(len(self.alice.get("/api/tasks").json()), 25)

    def test_sample_data_invalid_count(self):
        for count in ("0", "51", "-3", "abc"):
            with self.subTest(count=count):
                self.assertEqual(
                    self.alice.post(f"/api/sample-data?count={count}").status_code, 422)
        self.assertEqual(self.alice.get("/api/tasks").json(), [])


if __name__ == "__main__":
    unittest.main()