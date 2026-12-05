"""PostgreSQL (Neon) connection pool.

Why a pool: opening a database connection takes a network round trip plus encryption setup.
The pool keeps a few connections open and lends them to requests, one at a time.

Why autocommit: every statement is saved immediately, with no extra BEGIN/COMMIT trips to
the database. Where several statements must succeed or fail together, the code wraps them
in `with conn.transaction():`.
"""
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def create_pool(settings):
    return ConnectionPool(
        conninfo=settings.database_url,
        min_size=settings.db_pool_min,
        max_size=settings.db_pool_max,
        timeout=settings.db_pool_timeout,        # how long a request waits for a free connection
        max_idle=60,                              # close connections unused for a minute, so a
                                                  # quiet app lets Neon suspend its compute
        max_lifetime=900,
        check=ConnectionPool.check_connection,    # drop connections the server has closed
        kwargs={
            "autocommit": True,
            "row_factory": dict_row,              # rows behave like dicts: row["name"]
            "prepare_threshold": None,            # no server-side prepared statements: they
                                                  # gain us nothing and the pooler may not allow them
            "connect_timeout": 10,
        },
        name="study-planner",
        open=False,
    )
