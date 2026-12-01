import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from backend.models.task import Task, ValidationError
from backend.repository.db import Database
from backend.repository.task_repository import TaskNotFoundError, TaskRepository


def make_task(user_id, **overrides):
    data = dict(user_id=user_id, title="Read chapter 3", subject="Algebra",
                deadline=date(2026, 12, 15), priority=3, est_hours=2.5)
    data.update(overrides)
    return Task(**data)


class TestTaskRepository(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._folder.name) / "test.db")
        self.db.create_schema()
        self.repo = TaskRepository(self.db)
        with self.db.connection() as conn:
            self.alice = self._add_user(conn, "alice")
            self.bob = self._add_user(conn, "bob")

    def tearDown(self):
        self._folder.cleanup()

    @staticmethod
    def _add_user(conn, name):
        return conn.execute(
            "INSERT INTO users (username, password_hash, salt, created_at) "
            "VALUES (?, 'h', 's', '2026-12-01')", (name,)).lastrowid

    def ids_of(self, user_id):
        return {t.id for t in self.repo.load_all(user_id)}

    def test_insert_assigns_id_and_saves_all_fields(self):
        task = make_task(self.alice, subject="  Data   Structures ",
                         status="completed", created_at=date(2026, 11, 1))
        self.repo.insert(task)
        self.assertIsNotNone(task.id)
        self.assertEqual(self.repo.load_all(self.alice), [task])

    def test_ids_increase(self):
        first = self.repo.insert(make_task(self.alice))
        second = self.repo.insert(make_task(self.alice))
        self.assertGreater(second.id, first.id)

    def test_insert_with_explicit_id_restores_a_deleted_task(self):
        original = self.repo.insert(make_task(self.alice, status="completed",
                                              created_at=date(2026, 11, 1)))
        snapshot = original.copy()
        self.repo.delete(original.id, self.alice)
        self.repo.insert(snapshot)
        self.assertEqual(self.repo.load_all(self.alice), [snapshot])

    def test_explicit_id_already_in_use_is_rejected(self):
        existing = self.repo.insert(make_task(self.alice))
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.insert(make_task(self.alice, id=existing.id, title="Other"))
        self.assertEqual(self.repo.load_all(self.alice)[0].title, "Read chapter 3")

    def test_failed_insert_leaves_task_without_id(self):
        task = make_task(999)                       # no such user
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.insert(task)
        self.assertIsNone(task.id)

    def test_update_saves_editable_fields(self):
        task = self.repo.insert(make_task(self.alice))
        task.update(title="New", subject="Physics", deadline=date(2027, 1, 1),
                    priority=5, est_hours=4, status="completed")
        self.repo.update(task)
        self.assertEqual(self.repo.load_all(self.alice), [task])

    def test_update_of_another_users_task_fails_and_changes_nothing(self):
        task = self.repo.insert(make_task(self.alice))
        intruder = make_task(self.bob, id=task.id, title="Hacked")
        with self.assertRaises(TaskNotFoundError):
            self.repo.update(intruder)
        self.assertEqual(self.repo.load_all(self.alice)[0].title, "Read chapter 3")

    def test_update_without_id_is_rejected(self):
        with self.assertRaises(ValueError):
            self.repo.update(make_task(self.alice))

    def test_delete_removes_the_task(self):
        task = self.repo.insert(make_task(self.alice))
        self.repo.delete(task.id, self.alice)
        self.assertEqual(self.repo.load_all(self.alice), [])

    def test_delete_of_another_users_task_fails(self):
        task = self.repo.insert(make_task(self.alice))
        with self.assertRaises(TaskNotFoundError):
            self.repo.delete(task.id, self.bob)
        self.assertEqual(self.ids_of(self.alice), {task.id})

    def test_delete_of_missing_task_fails(self):
        with self.assertRaises(TaskNotFoundError):
            self.repo.delete(12345, self.alice)

    def test_load_all_returns_only_own_tasks(self):
        a1 = self.repo.insert(make_task(self.alice))
        a2 = self.repo.insert(make_task(self.alice))
        b1 = self.repo.insert(make_task(self.bob))
        self.assertEqual(self.ids_of(self.alice), {a1.id, a2.id})
        self.assertEqual(self.ids_of(self.bob), {b1.id})

    def test_load_all_for_user_without_tasks(self):
        self.assertEqual(self.repo.load_all(self.bob), [])

    def test_damaged_row_fails_loudly(self):
        self.repo.insert(make_task(self.alice))
        with self.db.connection() as conn:
            conn.execute("UPDATE tasks SET deadline = '2026-13-45'")   # passes GLOB check
        with self.assertRaises(ValidationError):
            self.repo.load_all(self.alice)


if __name__ == "__main__":
    unittest.main()