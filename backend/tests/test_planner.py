import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from backend.models.task import ValidationError
from backend.repository.db import Database
from backend.repository.task_repository import TaskNotFoundError, TaskRepository
from backend.services.planner import (NothingToRedoError, NothingToUndoError,
                                      PlannerService)


def day(n):
    return date(2026, 12, n)


class PlannerTestCase(unittest.TestCase):
    TODAY = day(1)

    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._folder.name) / "test.db")
        self.db.create_schema()
        self.repo = TaskRepository(self.db)
        with self.db.connection() as conn:
            self.alice = self._add_user(conn, "alice")
            self.bob = self._add_user(conn, "bob")
        self.planner = self.new_planner()

    def tearDown(self):
        self._folder.cleanup()

    @staticmethod
    def _add_user(conn, name):
        return conn.execute(
            "INSERT INTO users (username, password_hash, salt, created_at) "
            "VALUES (?, 'h', 's', '2026-12-01')", (name,)).lastrowid

    def new_planner(self):
        return PlannerService(self.repo, today=lambda: self.TODAY)

    def add(self, user=None, **overrides):
        data = dict(title="Task", subject="Math", deadline=day(15), priority=3, est_hours=1)
        data.update(overrides)
        return self.planner.add_task(user or self.alice, **data)

    def titles(self, tasks):
        return "".join(t.title for t in tasks)


class TestAddAndGet(PlannerTestCase):
    def test_add_returns_saved_task(self):
        task = self.add(title="A")
        self.assertIsNotNone(task.id)
        self.assertEqual(task.created_at, self.TODAY)
        self.assertEqual(self.planner.get_task(self.alice, task.id), task)
        self.assertEqual(self.repo.load_all(self.alice), [task])

    def test_invalid_add_changes_nothing(self):
        with self.assertRaises(ValidationError):
            self.add(priority=9)
        self.assertEqual(self.repo.load_all(self.alice), [])
        self.assertEqual(self.planner.list_tasks(self.alice), [])
        with self.assertRaises(NothingToUndoError):
            self.planner.undo(self.alice)

    def test_failed_database_write_leaves_memory_untouched(self):
        with mock.patch.object(self.repo, "insert", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.add()
        self.assertEqual(self.planner.list_tasks(self.alice), [])
        with self.assertRaises(NothingToUndoError):
            self.planner.undo(self.alice)

    def test_returned_tasks_are_copies(self):
        task = self.add(title="Original")
        task.title = "Hacked"
        self.planner.get_task(self.alice, task.id).title = "Hacked too"
        self.assertEqual(self.planner.get_task(self.alice, task.id).title, "Original")

    def test_unknown_or_bad_ids(self):
        for bad in (999, "1", None, True):
            with self.subTest(task_id=bad):
                with self.assertRaises(TaskNotFoundError):
                    self.planner.get_task(self.alice, bad)

    def test_bad_user_id(self):
        with self.assertRaises(ValueError):
            self.planner.list_tasks("alice")


class TestIsolation(PlannerTestCase):
    def test_users_cannot_touch_each_others_tasks(self):
        task = self.add(self.alice, title="Private")
        self.assertEqual(self.planner.list_tasks(self.bob), [])
        with self.assertRaises(TaskNotFoundError):
            self.planner.get_task(self.bob, task.id)
        with self.assertRaises(TaskNotFoundError):
            self.planner.edit_task(self.bob, task.id, title="Hacked")
        with self.assertRaises(TaskNotFoundError):
            self.planner.delete_task(self.bob, task.id)
        self.assertEqual(self.planner.get_task(self.alice, task.id).title, "Private")

    def test_undo_histories_are_separate(self):
        self.add(self.alice)
        with self.assertRaises(NothingToUndoError):
            self.planner.undo(self.bob)


class TestEdit(PlannerTestCase):
    def test_edit_updates_memory_and_database(self):
        task = self.add(title="Old")
        edited = self.planner.edit_task(self.alice, task.id, title="New", priority=5)
        self.assertEqual((edited.title, edited.priority), ("New", 5))
        self.assertEqual(self.repo.load_all(self.alice), [edited])

    def test_subject_change_moves_the_task(self):
        task = self.add(subject="Math")
        self.planner.edit_task(self.alice, task.id, subject="Physics")
        self.assertEqual(len(self.planner.list_tasks(self.alice, subject="physics")), 1)
        self.assertEqual(self.planner.list_tasks(self.alice, subject="math"), [])

    def test_invalid_edit_changes_nothing(self):
        task = self.add(title="Old")
        with self.assertRaises(ValidationError):
            self.planner.edit_task(self.alice, task.id, title="New", priority=99)
        self.assertEqual(self.planner.get_task(self.alice, task.id).title, "Old")
        self.assertEqual(self.repo.load_all(self.alice)[0].title, "Old")

    def test_protected_fields_cannot_be_edited(self):
        task = self.add()
        for name, value in (("id", 5), ("user_id", self.bob), ("created_at", day(2))):
            with self.subTest(field=name):
                with self.assertRaises(ValidationError):
                    self.planner.edit_task(self.alice, task.id, **{name: value})

    def test_edit_that_changes_nothing_records_no_undo_step(self):
        task = self.add(title="Same")
        self.planner.edit_task(self.alice, task.id, title="Same")
        self.assertEqual(self.planner.undo(self.alice).action, "add")

    def test_failed_database_write_leaves_memory_and_history_untouched(self):
        task = self.add(title="Old")
        with mock.patch.object(self.repo, "update", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.planner.edit_task(self.alice, task.id, title="New")
        self.assertEqual(self.planner.get_task(self.alice, task.id).title, "Old")
        self.assertEqual(self.planner.undo(self.alice).action, "add")

    def test_complete(self):
        task = self.add()
        done = self.planner.complete_task(self.alice, task.id)
        self.assertEqual(done.status, "completed")
        self.assertEqual(self.repo.load_all(self.alice)[0].status, "completed")


class TestDelete(PlannerTestCase):
    def test_delete_removes_everywhere(self):
        task = self.add()
        gone = self.planner.delete_task(self.alice, task.id)
        self.assertEqual(gone, task)
        self.assertEqual(self.repo.load_all(self.alice), [])
        with self.assertRaises(TaskNotFoundError):
            self.planner.get_task(self.alice, task.id)
        self.assertEqual(self.planner.list_tasks(self.alice, subject="math"), [])

    def test_ids_are_not_reused(self):
        first = self.add()
        self.planner.delete_task(self.alice, first.id)
        second = self.add()
        self.assertGreater(second.id, first.id)


class TestUndoRedo(PlannerTestCase):
    def test_undo_add_then_redo_restores_same_id(self):
        task = self.add(title="A")
        self.assertEqual(self.planner.undo(self.alice).action, "add")
        self.assertEqual(self.planner.list_tasks(self.alice), [])
        self.assertEqual(self.repo.load_all(self.alice), [])
        self.planner.redo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id), task)
        self.assertEqual(self.repo.load_all(self.alice), [task])

    def test_undo_delete_restores_original_id_and_full_state(self):
        task = self.add(subject="  Data   Structures ", status="completed", priority=4)
        self.planner.delete_task(self.alice, task.id)
        self.planner.undo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id), task)
        self.assertEqual(self.repo.load_all(self.alice), [task])
        self.assertEqual(len(self.planner.list_tasks(self.alice, subject="data structures")), 1)

    def test_undo_delete_restores_position_in_list(self):
        first, second, third = self.add(title="1"), self.add(title="2"), self.add(title="3")
        self.planner.delete_task(self.alice, second.id)
        self.planner.undo(self.alice)
        self.assertEqual(self.titles(self.planner.list_tasks(self.alice)), "123")

    def test_redo_delete(self):
        task = self.add()
        self.planner.delete_task(self.alice, task.id)
        self.planner.undo(self.alice)
        self.planner.redo(self.alice)
        with self.assertRaises(TaskNotFoundError):
            self.planner.get_task(self.alice, task.id)
        self.assertEqual(self.repo.load_all(self.alice), [])

    def test_undo_and_redo_edit(self):
        task = self.add(title="Old", subject="Math")
        edited = self.planner.edit_task(self.alice, task.id, title="New",
                                        subject="Physics", priority=5, deadline=day(20))
        self.planner.undo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id), task)
        self.assertEqual(self.repo.load_all(self.alice), [task])
        self.assertEqual(len(self.planner.list_tasks(self.alice, subject="math")), 1)
        self.assertEqual(self.planner.list_tasks(self.alice, subject="physics"), [])
        self.planner.redo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id), edited)
        self.assertEqual(self.repo.load_all(self.alice), [edited])

    def test_undo_and_redo_complete(self):
        task = self.add()
        self.planner.complete_task(self.alice, task.id)
        self.assertEqual(self.planner.undo(self.alice).action, "complete")
        self.assertEqual(self.planner.get_task(self.alice, task.id).status, "pending")
        self.planner.redo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id).status, "completed")

    def test_several_undos_walk_back_in_order(self):
        task = self.add(title="v1")
        self.planner.edit_task(self.alice, task.id, title="v2")
        self.planner.edit_task(self.alice, task.id, title="v3")
        seen = []
        for _ in range(3):
            self.planner.undo(self.alice)
            try:
                seen.append(self.planner.get_task(self.alice, task.id).title)
            except TaskNotFoundError:
                seen.append(None)
        self.assertEqual(seen, ["v2", "v1", None])

    def test_new_action_clears_redo(self):
        self.add(title="A")
        self.planner.undo(self.alice)
        self.add(title="B")
        with self.assertRaises(NothingToRedoError):
            self.planner.redo(self.alice)

    def test_empty_stacks_raise(self):
        with self.assertRaises(NothingToUndoError):
            self.planner.undo(self.alice)
        with self.assertRaises(NothingToRedoError):
            self.planner.redo(self.alice)

    def test_failed_undo_keeps_the_history(self):
        task = self.add()
        self.planner.edit_task(self.alice, task.id, title="New")
        with mock.patch.object(self.repo, "update", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.planner.undo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id).title, "New")
        self.assertEqual(self.planner.undo(self.alice).action, "edit")

    def test_returned_record_is_a_copy(self):
        task = self.add()
        record = self.planner.undo(self.alice)
        record.after.title = "Hacked"
        self.planner.redo(self.alice)
        self.assertEqual(self.planner.get_task(self.alice, task.id).title, "Task")


class TestRestart(PlannerTestCase):
    def test_tasks_survive_restart_but_history_does_not(self):
        task = self.add(title="Keep")
        self.planner.edit_task(self.alice, task.id, title="Kept")
        fresh = self.new_planner()
        self.assertEqual(self.titles(fresh.list_tasks(self.alice)), "Kept")
        with self.assertRaises(NothingToUndoError):
            fresh.undo(self.alice)

    def test_undo_result_is_saved_across_restart(self):
        task = self.add()
        self.planner.delete_task(self.alice, task.id)
        self.planner.undo(self.alice)
        self.assertEqual(self.new_planner().get_task(self.alice, task.id), task)


class TestListingAndRanking(PlannerTestCase):
    def setUp(self):
        super().setUp()
        for title, d, priority in (("a", 5, 2), ("b", 3, 5), ("c", 5, 4),
                                   ("d", 3, 5), ("e", 5, 2), ("f", 1, 1)):
            self.add(title=title, deadline=day(d), priority=priority)

    def test_default_order_is_insertion_order(self):
        self.assertEqual(self.titles(self.planner.list_tasks(self.alice)), "abcdef")

    def test_sort_by_deadline_is_stable(self):
        result = self.planner.list_tasks(self.alice, sort="deadline")
        self.assertEqual(self.titles(result), "fbdace"[:0] + "fbdace")

    def test_sort_descending_keeps_ties_in_order(self):
        result = self.planner.list_tasks(self.alice, sort="priority", order="desc")
        self.assertEqual(self.titles(result), "bdcaef")

    def test_two_level_sort(self):
        result = self.planner.list_tasks(self.alice, sort="deadline",
                                         then_sort="priority", then_order="desc")
        self.assertEqual(self.titles(result), "fbdcae")

    def test_title_sort_ignores_case(self):
        planner_user = self.bob
        for title in ("banana", "Apple", "cherry"):
            self.add(planner_user, title=title)
        result = self.planner.list_tasks(planner_user, sort="title")
        self.assertEqual([t.title for t in result], ["Apple", "banana", "cherry"])

    def test_subject_filter_ignores_case(self):
        self.add(title="x", subject="Physics")
        self.assertEqual(self.titles(self.planner.list_tasks(self.alice, subject=" PHYSICS ")), "x")
        self.assertEqual(self.planner.list_tasks(self.alice, subject="chemistry"), [])

    def test_invalid_options(self):
        bad_calls = [dict(sort="colour"), dict(sort="deadline", order="up"),
                     dict(then_sort="priority"), dict(sort="deadline", then_sort="x"),
                     dict(subject=5)]
        for options in bad_calls:
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    self.planner.list_tasks(self.alice, **options)

    def test_study_next_order_and_limit(self):
        self.assertEqual(self.titles(self.planner.study_next(self.alice)), "fbdca")
        self.assertEqual(self.titles(self.planner.study_next(self.alice, 3)), "fbd")
        self.assertEqual(len(self.planner.study_next(self.alice, 50)), 6)

    def test_study_next_skips_completed_tasks(self):
        b = self.planner.list_tasks(self.alice, subject="math")[1]
        self.planner.complete_task(self.alice, b.id)
        self.assertEqual(self.titles(self.planner.study_next(self.alice)), "fdcae")

    def test_study_next_invalid_n(self):
        for bad in (0, -1, 2.5, True, "3"):
            with self.subTest(n=bad):
                with self.assertRaises(ValueError):
                    self.planner.study_next(self.alice, bad)

    def test_study_next_with_no_tasks(self):
        self.assertEqual(self.planner.study_next(self.bob), [])

    def test_search(self):
        self.add(title="Read chapter", subject="Algebra")
        self.assertEqual(self.titles(self.planner.search(self.alice, "ALGEBRA")), "Read chapter"[:0] + "Read chapter")
        self.assertEqual(self.planner.search(self.alice, "nothing"), [])
        with self.assertRaises(ValueError):
            self.planner.search(self.alice, "  ")


class TestDueBetween(PlannerTestCase):
    def setUp(self):
        super().setUp()
        for title, d in zip("abcdef", (3, 5, 5, 5, 8, 9)):
            self.add(title=title, deadline=day(d))

    def test_range_with_duplicate_deadlines(self):
        self.assertEqual(self.titles(self.planner.due_between(self.alice, day(5), day(8))), "bcde")
        self.assertEqual(self.titles(self.planner.due_between(self.alice, day(5), day(5))), "bcd")

    def test_empty_ranges(self):
        self.assertEqual(self.planner.due_between(self.alice, day(10), day(20)), [])
        self.assertEqual(self.planner.due_between(self.alice, day(6), day(7)), [])
        self.assertEqual(self.planner.due_between(self.bob, day(1), day(30)), [])

    def test_view_refreshes_after_changes(self):
        b = self.planner.list_tasks(self.alice)[1]
        self.planner.edit_task(self.alice, b.id, deadline=day(20))
        self.assertEqual(self.titles(self.planner.due_between(self.alice, day(5), day(8))), "cde")
        self.add(title="g", deadline=day(6))
        self.assertEqual(self.titles(self.planner.due_between(self.alice, day(5), day(8))), "cdge")
        self.planner.undo(self.alice)
        self.planner.undo(self.alice)
        self.assertEqual(self.titles(self.planner.due_between(self.alice, day(5), day(8))), "bcde")

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            self.planner.due_between(self.alice, day(9), day(3))
        with self.assertRaises(ValueError):
            self.planner.due_between(self.alice, "2026-12-01", day(3))


class TestConcurrency(PlannerTestCase):
    def test_parallel_adds_stay_consistent(self):
        def worker(number):
            for i in range(25):
                self.add(title=f"t{number}-{i}")

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        tasks = self.planner.list_tasks(self.alice)
        self.assertEqual(len(tasks), 100)
        self.assertEqual(len({t.id for t in tasks}), 100)
        self.assertEqual(len(self.repo.load_all(self.alice)), 100)
        self.assertEqual(len(self.planner.list_tasks(self.alice, subject="math")), 100)


if __name__ == "__main__":
    unittest.main()