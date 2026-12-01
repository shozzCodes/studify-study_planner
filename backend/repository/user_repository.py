"""User and session repositories: the only code that runs SQL for these tables."""
import sqlite3
from collections import namedtuple

UserRecord = namedtuple("UserRecord", "id username password_hash salt")
SessionRecord = namedtuple("SessionRecord", "user_id expires_at")


class UsernameTakenError(ValueError):
    """A user with this username (ignoring case) already exists."""


def _to_user_record(row):
    if row is None:
        return None
    return UserRecord(row["id"], row["username"], row["password_hash"], row["salt"])


class UserRepository:
    def __init__(self, database):
        self.db = database

    def create(self, username, password_hash, salt, created_at):
        """Insert a user and return the new ID. Raises UsernameTakenError on a duplicate."""
        try:
            with self.db.connection() as conn:
                return conn.execute(
                    "INSERT INTO users (username, password_hash, salt, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (username, password_hash, salt, created_at)).lastrowid
        except sqlite3.IntegrityError as error:
            raise UsernameTakenError(username) from error

    def find_by_username(self, username):
        """UserRecord or None. The match ignores case (the column is NOCASE)."""
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?",
                               (username,)).fetchone()
        return _to_user_record(row)

    def find_by_id(self, user_id):
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _to_user_record(row)


class SessionRepository:
    def __init__(self, database):
        self.db = database

    def create(self, token_hash, user_id, expires_at):
        with self.db.connection() as conn:
            conn.execute("INSERT INTO sessions (token_hash, user_id, expires_at) "
                         "VALUES (?, ?, ?)", (token_hash, user_id, expires_at))

    def find(self, token_hash):
        """SessionRecord or None."""
        with self.db.connection() as conn:
            row = conn.execute("SELECT user_id, expires_at FROM sessions "
                               "WHERE token_hash = ?", (token_hash,)).fetchone()
        return None if row is None else SessionRecord(row["user_id"], row["expires_at"])

    def delete(self, token_hash):
        """Delete a session. Deleting a missing one is not an error."""
        with self.db.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))

    def delete_expired(self, now_iso):
        """Delete every session that expired at or before now_iso (same ISO format)."""
        with self.db.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_iso,))