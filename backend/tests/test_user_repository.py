import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.repository.db import Database
from backend.repository.user_repository import (SessionRepository, UserRepository,
                                                UsernameTakenError)


class RepositoryTestCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._folder.name) / "test.db")
        self.db.create_schema()
        self.users = UserRepository(self.db)
        self.sessions = SessionRepository(self.db)

    def tearDown(self):
        self._folder.cleanup()

    def make_user(self, name="alice"):
        return self.users.create(name, "hash", "salt", "2026-12-01")


class TestUserRepository(RepositoryTestCase):
    def test_create_and_find(self):
        user_id = self.make_user("Alice")
        by_name = self.users.find_by_username("Alice")
        self.assertEqual((by_name.id, by_name.username, by_name.password_hash, by_name.salt),
                         (user_id, "Alice", "hash", "salt"))
        self.assertEqual(self.users.find_by_id(user_id), by_name)

    def test_find_ignores_case_and_keeps_stored_spelling(self):
        self.make_user("Alice")
        self.assertEqual(self.users.find_by_username("aLICE").username, "Alice")

    def test_missing_user_is_none(self):
        self.assertIsNone(self.users.find_by_username("nobody"))
        self.assertIsNone(self.users.find_by_id(999))

    def test_duplicate_username_ignoring_case(self):
        self.make_user("Alice")
        with self.assertRaises(UsernameTakenError):
            self.make_user("ALICE")

    def test_ids_increase(self):
        self.assertLess(self.make_user("aaa"), self.make_user("bbb"))


class TestSessionRepository(RepositoryTestCase):
    def test_create_find_delete(self):
        user_id = self.make_user()
        self.sessions.create("tokenhash", user_id, "2026-12-08T09:00:00+00:00")
        found = self.sessions.find("tokenhash")
        self.assertEqual((found.user_id, found.expires_at),
                         (user_id, "2026-12-08T09:00:00+00:00"))
        self.sessions.delete("tokenhash")
        self.assertIsNone(self.sessions.find("tokenhash"))

    def test_delete_missing_is_fine(self):
        self.sessions.delete("nothing")

    def test_unknown_session_is_none(self):
        self.assertIsNone(self.sessions.find("nothing"))

    def test_session_needs_an_existing_user(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.sessions.create("t", 999, "2026-12-08T09:00:00+00:00")

    def test_delete_expired_keeps_live_sessions(self):
        user_id = self.make_user()
        self.sessions.create("old", user_id, "2026-12-01T09:00:00+00:00")
        self.sessions.create("edge", user_id, "2026-12-02T09:00:00+00:00")
        self.sessions.create("live", user_id, "2026-12-09T09:00:00+00:00")
        self.sessions.delete_expired("2026-12-02T09:00:00+00:00")
        self.assertIsNone(self.sessions.find("old"))
        self.assertIsNone(self.sessions.find("edge"))
        self.assertIsNotNone(self.sessions.find("live"))


if __name__ == "__main__":
    unittest.main()