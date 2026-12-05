"""One-time setup of the test database:  python -m backend.tests.prepare_test_db

Applies the migrations and marks the database as a test database (see dbtest.py).
Refuses a database that holds real users, or that is the same as your app database.
"""
import sys

import psycopg

from backend.config import redact
from backend.migrate import migrate
from backend.tests import dbtest


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    url = dbtest.test_url()
    if not url:
        print("Error: set TEST_DATABASE_URL (a separate Neon branch) in .env first.", file=sys.stderr)
        return 1
    try:
        dbtest.refuse_if_real_database(url)
    except RuntimeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"Test database: {redact(url)}")
    try:
        migrate(url)
        with dbtest.connect(url) as conn:
            if not dbtest.has_marker(conn):
                users = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
                if users and "--force" not in args:
                    print(f"Error: this database already holds {users} user(s). Tests would erase "
                          "them. Use a fresh, empty branch (or pass --force if you are sure).",
                          file=sys.stderr)
                    return 1
                conn.execute(f"CREATE TABLE {dbtest.MARKER_TABLE} (created_at TIMESTAMPTZ DEFAULT now())")
                conn.execute(f"INSERT INTO {dbtest.MARKER_TABLE} DEFAULT VALUES")
                print("Marked as a test database.")
            else:
                print("Already marked as a test database.")
    except psycopg.OperationalError as error:
        print(f"Error: could not connect: {str(error).splitlines()[0]}", file=sys.stderr)
        return 1
    print("Ready. Run the tests with: python -m unittest discover -s backend/tests -t .")
    return 0


if __name__ == "__main__":
    sys.exit(main())
