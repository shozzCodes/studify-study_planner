import tempfile
import threading
import unittest
from pathlib import Path

import psycopg

from backend import migrate as m
from backend.tests import dbtest


def write(folder, files):
    for name, sql in files.items():
        (Path(folder) / name).write_text(sql)


class MigrationTestCase(unittest.TestCase):
    def setUp(self):
        self.url = dbtest.require_url()
        scratch = dbtest.scratch_schema(self.url)
        self.schema, self.kw = scratch.__enter__()
        self.addCleanup(scratch.__exit__, None, None, None)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def tables(self):
        with dbtest.connect(self.url) as conn:
            return {r["table_name"] for r in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (self.schema,))}

    def run_migrations(self, **extra):
        return m.migrate(self.url, directory=self.folder.name, **self.kw, **extra)


class TestRealMigrations(MigrationTestCase):
    def test_initial_migration_builds_every_table(self):
        applied = m.migrate(self.url, **self.kw)
        self.assertEqual(applied, ["001"])
        self.assertEqual(self.tables(), {"users", "auth_sessions", "subjects", "tasks",
                                         "study_sessions", "schema_migrations"})

    def test_running_twice_applies_nothing_the_second_time(self):
        m.migrate(self.url, **self.kw)
        self.assertEqual(m.migrate(self.url, **self.kw), [])

    def test_status(self):
        self.assertEqual(m.status(self.url, **self.kw), ([], ["001"]))
        m.migrate(self.url, **self.kw)
        self.assertEqual(m.status(self.url, **self.kw), (["001"], []))


class TestRunnerBehaviour(MigrationTestCase):
    def test_applies_in_numeric_order(self):
        write(self.folder.name, {
            "010_third.sql": "INSERT INTO log VALUES ('third');",
            "001_first.sql": "CREATE TABLE log (note TEXT);\nINSERT INTO log VALUES ('first');",
            "002_second.sql": "INSERT INTO log VALUES ('second');"})
        self.assertEqual(self.run_migrations(), ["001", "002", "010"])
        with dbtest.connect(self.url, **self.kw) as conn:
            self.assertEqual([r["note"] for r in conn.execute("SELECT note FROM log")],
                             ["first", "second", "third"])

    def test_only_new_files_are_applied_later(self):
        write(self.folder.name, {"001_a.sql": "CREATE TABLE a (x INT);"})
        self.assertEqual(self.run_migrations(), ["001"])
        write(self.folder.name, {"002_b.sql": "CREATE TABLE b (x INT);"})
        self.assertEqual(self.run_migrations(), ["002"])

    def test_editing_an_applied_migration_is_refused(self):
        write(self.folder.name, {"001_a.sql": "CREATE TABLE a (x INT);"})
        self.run_migrations()
        write(self.folder.name, {"001_a.sql": "CREATE TABLE a (x INT, y INT);"})
        with self.assertRaises(m.MigrationError) as caught:
            self.run_migrations()
        self.assertIn("changed after it was applied", str(caught.exception))

    def test_database_ahead_of_the_code_is_detected(self):
        write(self.folder.name, {"001_a.sql": "CREATE TABLE a (x INT);",
                                 "002_b.sql": "CREATE TABLE b (x INT);"})
        self.run_migrations()
        (Path(self.folder.name) / "002_b.sql").unlink()
        with dbtest.connect(self.url, **self.kw) as conn:
            with self.assertRaises(m.MigrationError):
                m.pending_migrations(conn, m.load_migrations(self.folder.name))

    def test_a_failing_migration_leaves_no_trace(self):
        write(self.folder.name, {"001_ok.sql": "CREATE TABLE ok (x INT);",
                                 "002_bad.sql": "CREATE TABLE half (x INT);\nSELECT 1/0;"})
        with self.assertRaises(psycopg.errors.DivisionByZero):
            self.run_migrations()
        self.assertIn("ok", self.tables())
        self.assertNotIn("half", self.tables())
        self.assertEqual(m.status(self.url, self.folder.name, **self.kw)[0], ["001"])

    def test_concurrent_runners_apply_each_migration_once(self):
        write(self.folder.name, {"001_a.sql": "CREATE TABLE a (x INT);",
                                 "002_b.sql": "CREATE TABLE b (x INT);"})
        results, errors = [], []

        def runner():
            try:
                results.append(self.run_migrations())
            except Exception as error:         # noqa: BLE001
                errors.append(error)

        threads = [threading.Thread(target=runner) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(sorted(v for r in results for v in r), ["001", "002"])

    def test_bad_file_names_and_duplicate_versions_are_rejected(self):
        write(self.folder.name, {"create_tables.sql": "SELECT 1;"})
        with self.assertRaises(m.MigrationError):
            m.load_migrations(self.folder.name)
        (Path(self.folder.name) / "create_tables.sql").unlink()
        write(self.folder.name, {"001_a.sql": "SELECT 1;", "001_b.sql": "SELECT 2;"})
        with self.assertRaises(m.MigrationError):
            m.load_migrations(self.folder.name)

    def test_empty_folder_is_fine(self):
        self.assertEqual(self.run_migrations(), [])


if __name__ == "__main__":
    unittest.main()
