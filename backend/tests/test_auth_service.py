import hashlib
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from backend.models.task import ValidationError
from backend.repository.db import Database
from backend.repository.user_repository import (SessionRepository, UserRepository,
                                                UsernameTakenError)
from backend.services.auth_service import (AuthService, InvalidCredentialsError,
                                           hash_password, hash_token, verify_password)

ITERATIONS = 1000            # fast for tests; production uses the default


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._folder.name) / "test.db")
        self.db.create_schema()
        self.users = UserRepository(self.db)
        self.sessions = SessionRepository(self.db)
        self.clock = Clock()
        self.auth = self.new_service()

    def tearDown(self):
        self._folder.cleanup()

    def new_service(self):
        return AuthService(self.users, self.sessions, iterations=ITERATIONS, now=self.clock)

    def session_count(self):
        with self.db.connection() as conn:
            return conn.execute("SELECT COUNT(*) AS n FROM sessions").fetchone()["n"]


class TestPasswordHashing(unittest.TestCase):
    def test_same_input_same_hash(self):
        self.assertEqual(hash_password("secret123", "ab" * 16, 1000),
                         hash_password("secret123", "ab" * 16, 1000))

    def test_salt_and_password_change_the_hash(self):
        base = hash_password("secret123", "ab" * 16, 1000)
        self.assertNotEqual(base, hash_password("secret123", "cd" * 16, 1000))
        self.assertNotEqual(base, hash_password("secret124", "ab" * 16, 1000))

    def test_format_stores_algorithm_and_iterations(self):
        self.assertTrue(hash_password("x" * 8, "ab" * 16, 1234).startswith("pbkdf2_sha256$1234$"))

    def test_verify(self):
        stored = hash_password("secret123", "ab" * 16, 1000)
        self.assertTrue(verify_password("secret123", "ab" * 16, stored))
        self.assertFalse(verify_password("wrong", "ab" * 16, stored))
        self.assertFalse(verify_password("secret123", "cd" * 16, stored))

    def test_verify_never_raises_on_bad_data(self):
        for stored in ("", "garbage", "md5$1$00", "pbkdf2_sha256$x$00", None):
            with self.subTest(stored=stored):
                self.assertFalse(verify_password("secret123", "ab" * 16, stored))
        self.assertFalse(verify_password("bad\ud800", "ab" * 16,
                                         hash_password("secret123", "ab" * 16, 1000)))

    def test_token_hash_is_sha256(self):
        self.assertEqual(hash_token("abc"), hashlib.sha256(b"abc").hexdigest())


class TestRegister(AuthTestCase):
    def test_register_returns_user(self):
        user = self.auth.register("Alice", "password1")
        self.assertEqual(user.username, "Alice")
        self.assertIsNotNone(user.id)

    def test_password_is_stored_hashed_with_salt(self):
        self.auth.register("Alice", "password1")
        record = self.users.find_by_username("Alice")
        self.assertNotIn("password1", record.password_hash)
        self.assertTrue(record.password_hash.startswith("pbkdf2_sha256$"))
        self.assertEqual(len(record.salt), 32)

    def test_same_password_gets_different_hashes(self):
        self.auth.register("Alice", "password1")
        self.auth.register("Bobby", "password1")
        self.assertNotEqual(self.users.find_by_username("Alice").password_hash,
                            self.users.find_by_username("Bobby").password_hash)

    def test_invalid_input_is_rejected(self):
        for username, password in (("ab", "password1"), ("Alice", "short"),
                                   ("bad name", "password1"), (None, "password1"),
                                   ("Alice", None)):
            with self.subTest(username=username, password=password):
                with self.assertRaises(ValidationError):
                    self.auth.register(username, password)
        self.assertIsNone(self.users.find_by_username("Alice"))

    def test_duplicate_username_ignoring_case(self):
        self.auth.register("Alice", "password1")
        with self.assertRaises(UsernameTakenError):
            self.auth.register("ALICE", "otherpass1")


class TestLogin(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.auth.register("Alice", "password1")

    def test_login_returns_a_working_token(self):
        token = self.auth.login("Alice", "password1")
        self.assertEqual(self.auth.user_for_token(token), self.user)

    def test_username_is_case_insensitive_at_login(self):
        token = self.auth.login("aLiCe", "password1")
        self.assertEqual(self.auth.user_for_token(token).id, self.user.id)

    def test_failures_use_one_message(self):
        messages = set()
        for username, password in (("Alice", "wrongpass1"), ("Nobody", "password1"),
                                   (None, "password1"), ("Alice", None), (5, 5)):
            with self.subTest(username=username):
                with self.assertRaises(InvalidCredentialsError) as caught:
                    self.auth.login(username, password)
                messages.add(str(caught.exception))
        self.assertEqual(len(messages), 1)

    def test_unknown_user_still_costs_a_hash(self):
        with mock.patch.object(hashlib, "pbkdf2_hmac", wraps=hashlib.pbkdf2_hmac) as spy:
            with self.assertRaises(InvalidCredentialsError):
                self.auth.login("Nobody", "password1")
        self.assertEqual(spy.call_count, 1)

    def test_each_login_gets_its_own_token(self):
        first = self.auth.login("Alice", "password1")
        second = self.auth.login("Alice", "password1")
        self.assertNotEqual(first, second)
        self.assertEqual(self.session_count(), 2)

    def test_only_the_token_hash_is_stored(self):
        token = self.auth.login("Alice", "password1")
        with self.db.connection() as conn:
            stored = [row["token_hash"] for row in conn.execute("SELECT token_hash FROM sessions")]
        self.assertEqual(stored, [hash_token(token)])
        self.assertNotIn(token, stored)


class TestSessions(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.auth.register("Alice", "password1")
        self.token = self.auth.login("Alice", "password1")

    def test_garbage_tokens_are_unknown(self):
        for token in (None, "", "nope", 5, "bad\ud800token"):
            with self.subTest(token=token):
                self.assertIsNone(self.auth.user_for_token(token))

    def test_logout_ends_the_session(self):
        self.auth.logout(self.token)
        self.assertIsNone(self.auth.user_for_token(self.token))
        self.assertEqual(self.session_count(), 0)
        self.assertEqual(len(self.auth._cache), 0)

    def test_logout_twice_and_with_garbage_is_fine(self):
        self.auth.logout(self.token)
        self.auth.logout(self.token)
        for token in (None, "", "nope", 5, "bad\ud800token"):
            self.auth.logout(token)

    def test_logout_only_affects_one_session(self):
        other = self.auth.login("Alice", "password1")
        self.auth.logout(self.token)
        self.assertEqual(self.auth.user_for_token(other), self.user)

    def test_session_expires_after_seven_days(self):
        self.clock.now += timedelta(days=7) - timedelta(seconds=1)
        self.assertEqual(self.auth.user_for_token(self.token), self.user)
        self.clock.now += timedelta(seconds=1)
        self.assertIsNone(self.auth.user_for_token(self.token))
        self.assertEqual(self.session_count(), 0)

    def test_expired_sessions_are_cleaned_on_login(self):
        self.clock.now += timedelta(days=8)
        self.auth.login("Alice", "password1")
        self.assertEqual(self.session_count(), 1)

    def test_session_survives_a_server_restart(self):
        restarted = self.new_service()
        self.assertEqual(restarted.user_for_token(self.token), self.user)
        self.assertEqual(len(restarted._cache), 1)

    def test_logout_after_restart_still_works(self):
        restarted = self.new_service()
        restarted.logout(self.token)
        self.assertIsNone(restarted.user_for_token(self.token))
        self.assertIsNone(self.new_service().user_for_token(self.token))


if __name__ == "__main__":
    unittest.main()