import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.repository.db import Database

INSERT_USER = ("INSERT INTO users (username, password_hash, salt, created_at) "
               "VALUES (?, 'hash', 'salt', '2026-12-01')")
INSERT_TASK = ("INSERT INTO tasks (user_id, title, subject, deadline, priority, "
               "est_hours, created_at) "
               "VALUES (?, 'T', 'S', '2026-12-15', 3, 1.0, '2026-12-01')")


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._folder.name) / "test.db")
        self.db.create_schema()

    def tearDown(self):
        self._folder.cleanup()

    def add_user(self, conn, name="ali"):
        return conn.execute(INSERT_USER, (name,)).lastrowid

    def test_tables_exist(self):
        with self.db.connection() as conn:
            names = {row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue({"users", "sessions", "tasks"} <= names)

    def test_create_schema_twice_is_safe(self):
        self.db.create_schema()

    def test_foreign_key_is_enforced(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as conn:
                conn.execute(INSERT_TASK, (999,))      # no such user

    def test_check_constraint_rejects_bad_priority(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as conn:
                uid = self.add_user(conn)
                conn.execute("UPDATE tasks SET priority = 9")   # no rows: harmless
                conn.execute(INSERT_TASK.replace("3, 1.0", "9, 1.0"), (uid,))

    def test_username_is_unique_ignoring_case(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as conn:
                self.add_user(conn, "Ali")
                self.add_user(conn, "ali")

    def test_deleted_task_id_is_never_reused(self):
        with self.db.connection() as conn:
            uid = self.add_user(conn)
            conn.execute(INSERT_TASK, (uid,))
            second = conn.execute(INSERT_TASK, (uid,)).lastrowid
            conn.execute("DELETE FROM tasks WHERE id = ?", (second,))
            third = conn.execute(INSERT_TASK, (uid,)).lastrowid
        self.assertGreater(third, second)

    def test_deleted_id_can_be_reinserted_explicitly(self):
        with self.db.connection() as conn:
            uid = self.add_user(conn)
            first = conn.execute(INSERT_TASK, (uid,)).lastrowid
            conn.execute("DELETE FROM tasks WHERE id = ?", (first,))
            conn.execute(INSERT_TASK.replace("(user_id,", "(id, user_id,")
                         .replace("VALUES (?,", "VALUES (?, ?,"), (first, uid))
            row = conn.execute("SELECT id FROM tasks").fetchone()
        self.assertEqual(row["id"], first)

    def test_explicit_duplicate_id_is_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as conn:
                uid = self.add_user(conn)
                first = conn.execute(INSERT_TASK, (uid,)).lastrowid
                conn.execute(INSERT_TASK.replace("(user_id,", "(id, user_id,")
                             .replace("VALUES (?,", "VALUES (?, ?,"), (first, uid))

    def test_error_rolls_back_everything(self):
        with self.assertRaises(RuntimeError):
            with self.db.connection() as conn:
                self.add_user(conn)
                raise RuntimeError("simulated failure")
        with self.db.connection() as conn:
            count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()