"""The database rules the application relies on, checked directly against PostgreSQL."""
import unittest

from psycopg import errors

from backend.tests import dbtest


class SchemaTestCase(unittest.TestCase):
    def setUp(self):
        self.url = dbtest.reset_database()
        self.conn = dbtest.connect(self.url)
        self.addCleanup(self.conn.close)

    def user(self, name="ali"):
        return self.conn.execute(
            "INSERT INTO users (username, password_hash, salt, created_at) VALUES (%s, 'h', 's', 'now') "
            "RETURNING id", (name,)).fetchone()["id"]

    def subject(self, user_id, name="Math"):
        return self.conn.execute(
            "INSERT INTO subjects (user_id, name, created_at) VALUES (%s, %s, 'now') RETURNING id",
            (user_id, name)).fetchone()["id"]

    def task(self, user_id, subject_id=None, due=None, title="T"):
        return self.conn.execute(
            "INSERT INTO tasks (user_id, subject_id, title, due_date, created_at) "
            "VALUES (%s, %s, %s, %s, 'now') RETURNING id", (user_id, subject_id, title, due)).fetchone()["id"]

    def session(self, user_id, subject_id=None):
        return self.conn.execute(
            "INSERT INTO study_sessions (user_id, subject_id, session_date, start_time, duration_minutes, "
            "actual_minutes, created_at) VALUES (%s, %s, '2026-12-01', '09:00', 30, 30, 'now') RETURNING id", (user_id, subject_id)).fetchone()["id"]

    def count(self, table):
        return self.conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]


class TestConstraints(SchemaTestCase):
    def test_check_constraints_reject_bad_values(self):
        uid = self.user()
        bad = [
            "INSERT INTO users (username, password_hash, salt, created_at, theme) VALUES ('x','h','s','n','neon')",
            "INSERT INTO users (username, password_hash, salt, created_at, week_starts_on) VALUES ('y','h','s','n','friday')",
            "INSERT INTO users (username, password_hash, salt, created_at, daily_goal_minutes) VALUES ('z','h','s','n',5)",
            f"INSERT INTO tasks (user_id, title, priority, created_at) VALUES ({uid}, 'T', 'urgent', 'n')",
            f"INSERT INTO study_sessions (user_id, session_date, start_time, duration_minutes, actual_minutes, created_at) VALUES ({uid}, 'd', 't', 4, 30, 'n')",
            f"INSERT INTO study_sessions (user_id, session_date, start_time, duration_minutes, actual_minutes, created_at) VALUES ({uid}, 'd', 't', 481, 30, 'n')",
            f"INSERT INTO study_sessions (user_id, session_date, start_time, duration_minutes, actual_minutes, created_at) VALUES ({uid}, 'd', 't', 30, 4, 'n')",
            f"INSERT INTO study_sessions (user_id, session_date, start_time, duration_minutes, actual_minutes, created_at) VALUES ({uid}, 'd', 't', 30, 481, 'n')",
        ]
        for sql in bad:
            with self.subTest(sql=sql[:60]):
                with self.assertRaises(errors.CheckViolation):
                    self.conn.execute(sql)

    def test_usernames_are_unique_ignoring_case(self):
        self.user("Ali")
        with self.assertRaises(errors.UniqueViolation):
            self.user("ALI")

    def test_subject_names_are_unique_per_user_ignoring_case(self):
        first, second = self.user("ali"), self.user("bob")
        self.subject(first, "Math")
        with self.assertRaises(errors.UniqueViolation):
            self.subject(first, "MATH")
        self.subject(second, "math")            # another user may reuse the name

    def test_rows_need_an_existing_owner_and_subject(self):
        with self.assertRaises(errors.ForeignKeyViolation):
            self.task(99999)
        uid = self.user()
        with self.assertRaises(errors.ForeignKeyViolation):
            self.task(uid, subject_id=99999)

    def test_ids_are_never_reused(self):
        uid = self.user()
        first = self.task(uid)
        self.conn.execute("DELETE FROM tasks WHERE id = %s", (first,))
        self.assertGreater(self.task(uid), first)

    def test_dates_stored_as_text_sort_and_compare_like_dates(self):
        uid = self.user()
        for due in (None, "2026-12-05", "2026-01-31", "2026-12-01"):
            self.task(uid, due=due)
        order = [r["due_date"] for r in self.conn.execute(
            "SELECT due_date FROM tasks ORDER BY due_date IS NULL, due_date")]
        self.assertEqual(order, ["2026-01-31", "2026-12-01", "2026-12-05", None])
        self.assertEqual(self.conn.execute(
            "SELECT count(*) AS n FROM tasks WHERE due_date < '2026-12-02'").fetchone()["n"], 2)


class TestDeletionRules(SchemaTestCase):
    def test_deleting_a_user_removes_everything_they_own(self):
        uid, other = self.user("ali"), self.user("bob")
        sid = self.subject(uid)
        self.task(uid, sid)
        self.session(uid, sid)
        self.conn.execute("INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES ('t', %s, 'x')", (uid,))
        self.task(other)
        self.conn.execute("DELETE FROM users WHERE id = %s", (uid,))
        for table in ("subjects", "study_sessions", "auth_sessions"):
            self.assertEqual(self.count(table), 0, table)
        self.assertEqual(self.count("tasks"), 1)            # the other user's task stays

    def test_deleting_a_subject_keeps_tasks_and_sessions(self):
        uid = self.user()
        sid = self.subject(uid)
        tid, xid = self.task(uid, sid), self.session(uid, sid)
        self.conn.execute("DELETE FROM subjects WHERE id = %s", (sid,))
        self.assertIsNone(self.conn.execute("SELECT subject_id FROM tasks WHERE id = %s", (tid,)).fetchone()["subject_id"])
        self.assertIsNone(self.conn.execute("SELECT subject_id FROM study_sessions WHERE id = %s", (xid,)).fetchone()["subject_id"])


class TestTestDatabaseGuard(unittest.TestCase):
    def test_refuses_a_database_without_the_marker(self):
        url = dbtest.require_url()
        with dbtest.scratch_schema(url) as (_, kw):
            with dbtest.connect(url, **kw) as conn:
                self.assertFalse(dbtest.has_marker(conn))      # a schema with no marker

    def test_same_database_is_recognised_through_pooled_and_direct_urls(self):
        pooled = "postgresql://u:p@ep-abc-pooler.eu.aws.neon.tech/neondb?sslmode=require"
        direct = "postgresql://u:p@ep-abc.eu.aws.neon.tech/neondb?sslmode=require"
        other = "postgresql://u:p@ep-xyz.eu.aws.neon.tech/neondb?sslmode=require"
        self.assertEqual(dbtest.identity(pooled), dbtest.identity(direct))
        self.assertNotEqual(dbtest.identity(direct), dbtest.identity(other))

    def test_refuses_the_real_database(self):
        from unittest import mock
        url = "postgresql://u:p@ep-abc.eu.aws.neon.tech/neondb"
        with mock.patch.dict("os.environ", {"DATABASE_URL": url.replace("ep-abc", "ep-abc-pooler")}):
            with self.assertRaises(RuntimeError):
                dbtest.refuse_if_real_database(url)
        with mock.patch.dict("os.environ", {"DATABASE_URL": "", "DIRECT_DATABASE_URL": ""}):
            dbtest.refuse_if_real_database(url)               # fine when nothing matches


if __name__ == "__main__":
    unittest.main()
