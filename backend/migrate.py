"""Database migrations: numbered SQL files in backend/migrations/, applied in order.

    python -m backend.migrate            apply everything that is pending
    python -m backend.migrate --status   show what is applied and what is pending

Run this as its own step (locally, or as a release step on the server), never from
inside the web app. Uses DIRECT_DATABASE_URL when set: migrations need a direct
(non-pooled) connection.
"""
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
LOCK_ID = 7_351_204_001            # arbitrary number: "only one migration runner at a time"
_NAME = re.compile(r"^(\d{3,})_([a-z0-9_]+)\.sql$")

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    checksum   TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
)"""


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    sql: str
    checksum: str


def load_migrations(directory=MIGRATIONS_DIR):
    found, seen = [], set()
    for path in sorted(Path(directory).glob("*.sql")):
        match = _NAME.match(path.name)
        if not match:
            raise MigrationError(f"{path.name}: migration files must be named like 001_create_tables.sql")
        version = match.group(1)
        if version in seen:
            raise MigrationError(f"two migration files share version {version}")
        seen.add(version)
        sql = path.read_text(encoding="utf-8")
        found.append(Migration(version, match.group(2), sql, hashlib.sha256(sql.encode()).hexdigest()))
    return found


def applied_versions(conn):
    """{version: checksum} of what the database has already applied."""
    exists = conn.execute("SELECT to_regclass('schema_migrations') AS t").fetchone()["t"]
    if exists is None:
        return {}
    return {r["version"]: r["checksum"]
            for r in conn.execute("SELECT version, checksum FROM schema_migrations")}


def pending_migrations(conn, migrations=None):
    """Migrations not yet applied. Raises if history was edited or the database is ahead."""
    migrations = load_migrations() if migrations is None else migrations
    done = applied_versions(conn)
    known = {m.version: m for m in migrations}
    for version, checksum in done.items():
        if version not in known:
            raise MigrationError(
                f"The database has migration {version}, which this code does not know. "
                "Deploy the newer code first.")
        if known[version].checksum != checksum:
            raise MigrationError(
                f"Migration {version} was changed after it was applied. "
                "Never edit an applied migration; add a new one instead.")
    return [m for m in migrations if m.version not in done]


def migrate(url, directory=MIGRATIONS_DIR, **connect_kwargs):
    """Apply pending migrations, each in its own transaction. Returns the versions applied."""
    migrations = load_migrations(directory)
    applied = []
    with psycopg.connect(url, autocommit=True, row_factory=dict_row,
                         connect_timeout=15, **connect_kwargs) as conn:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
            conn.execute(CREATE_TABLE)
        for migration in migrations:
            with conn.transaction():                 # all of this migration, or nothing
                conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
                row = conn.execute("SELECT checksum FROM schema_migrations WHERE version = %s",
                                   (migration.version,)).fetchone()
                if row:
                    if row["checksum"] != migration.checksum:
                        raise MigrationError(
                            f"Migration {migration.version} was changed after it was applied. "
                            "Never edit an applied migration; add a new one instead.")
                    continue
                conn.execute(migration.sql)
                conn.execute("INSERT INTO schema_migrations (version, name, checksum) VALUES (%s, %s, %s)",
                             (migration.version, migration.name, migration.checksum))
                applied.append(migration.version)
    return applied


def status(url, directory=MIGRATIONS_DIR, **connect_kwargs):
    """Returns (applied versions, pending versions)."""
    with psycopg.connect(url, autocommit=True, row_factory=dict_row,
                         connect_timeout=15, **connect_kwargs) as conn:
        pending = pending_migrations(conn, load_migrations(directory))
        return sorted(applied_versions(conn)), [m.version for m in pending]


def main(argv=None):
    from backend.config import ConfigError, Settings, redact
    args = sys.argv[1:] if argv is None else argv
    try:
        settings = Settings.from_env()
        url = settings.migration_url
        print(f"Database: {redact(url)}")
        if "--status" in args:
            done, todo = status(url)
            print(f"Applied: {', '.join(done) or 'none'}")
            print(f"Pending: {', '.join(todo) or 'none'}")
            return 0
        applied = migrate(url)
        print(f"Applied: {', '.join(applied)}" if applied else "Database is already up to date.")
        return 0
    except (ConfigError, MigrationError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except psycopg.OperationalError as error:
        # The message of a connection error can contain host details; show only the first line.
        print(f"Error: could not connect to the database: {str(error).splitlines()[0]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
