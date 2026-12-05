"""Check the database settings without changing anything:  python -m backend.check_db

Connects with the URLs from your .env, reports what it found (host names only, never
credentials), times a few round trips, and shows the migration status. Run it after you
fill in .env and any time you suspect a connection problem."""
import statistics
import sys
import time
from urllib.parse import urlsplit

import psycopg

from backend.config import ConfigError, Settings, redact
from backend.migrate import MigrationError, status


def _host(url):
    return urlsplit(url).hostname or ""


def _check(label, url, expect_pooled):
    """Returns True when the connection works."""
    print(f"\n{label}\n  target: {redact(url)}")
    host = _host(url)
    if host.endswith("neon.tech"):
        pooled = "-pooler" in host
        if expect_pooled and not pooled:
            print("  note: this is a DIRECT Neon URL. The app should use the POOLED one "
                  "(host name contains '-pooler').")
        if not expect_pooled and pooled:
            print("  note: this is a POOLED Neon URL. Migrations should use the DIRECT one "
                  "(no '-pooler' in the host name).")
    try:
        started = time.perf_counter()
        with psycopg.connect(url, autocommit=True, connect_timeout=20) as conn:
            connected = (time.perf_counter() - started) * 1000
            version = conn.execute("SHOW server_version").fetchone()[0]
            trips = []
            for _ in range(5):
                started = time.perf_counter()
                conn.execute("SELECT 1")
                trips.append((time.perf_counter() - started) * 1000)
    except psycopg.OperationalError as error:
        print(f"  FAILED: {str(error).splitlines()[0]}")
        return False
    print(f"  connected in {connected:.0f} ms (a sleeping Neon database adds a wake-up delay here)")
    print(f"  PostgreSQL {version}")
    print(f"  round trip (SELECT 1): median {statistics.median(trips):.1f} ms, slowest {max(trips):.1f} ms")
    return True


def main():
    try:
        settings = Settings.from_env()
    except ConfigError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    ok = _check("App connection (DATABASE_URL)", settings.database_url, expect_pooled=True)
    if settings.direct_database_url:
        ok = _check("Migration connection (DIRECT_DATABASE_URL)",
                    settings.direct_database_url, expect_pooled=False) and ok
    else:
        print("\nDIRECT_DATABASE_URL is not set: migrations will use DATABASE_URL.")
    if ok:
        try:
            applied, pending = status(settings.migration_url)
            print(f"\nMigrations: applied {', '.join(applied) or 'none'}; pending {', '.join(pending) or 'none'}")
            if pending:
                print("Run:  python -m backend.migrate")
        except (MigrationError, psycopg.Error) as error:
            print(f"\nMigrations: could not read status: {str(error).splitlines()[0]}")
            ok = False
    print("\nResult:", "everything is reachable." if ok else "a problem was found (see above).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
