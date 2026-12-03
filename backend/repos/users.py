"""Users and login sessions."""
import sqlite3
from datetime import datetime, timedelta, timezone

from backend.errors import AppError
from backend.repos.common import now_iso
from backend.security import hash_token, new_token

SETTING_KEYS = ("theme", "week_starts_on", "daily_goal_minutes", "default_session_minutes")


def public(row):
    return {"id": row["id"], "username": row["username"],
            "display_name": row["display_name"] or row["username"],
            "settings": {key: row[key] for key in SETTING_KEYS}}


def create(conn, username, password_hash, salt, display_name):
    try:
        cursor = conn.execute(
            "INSERT INTO users (username, password_hash, salt, display_name, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, password_hash, salt, display_name or username, now_iso()))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise AppError(409, "username_taken", "That username is already taken.",
                       {"username": "That username is already taken."}) from None
    return cursor.lastrowid


def by_username(conn, username):
    return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def by_id(conn, user_id):
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def update_settings(conn, user_id, changes):
    allowed = ("display_name",) + SETTING_KEYS
    pairs = [(key, value) for key, value in changes.items() if key in allowed]
    if pairs:
        sets = ", ".join(f"{key} = ?" for key, _ in pairs)
        conn.execute(f"UPDATE users SET {sets} WHERE id = ?",
                     [value for _, value in pairs] + [user_id])
        conn.commit()
    return by_id(conn, user_id)


def set_password(conn, user_id, password_hash, salt, keep_token=None):
    conn.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                 (password_hash, salt, user_id))
    conn.execute("DELETE FROM auth_sessions WHERE user_id = ? AND token_hash != ?",
                 (user_id, hash_token(keep_token) if keep_token else ""))
    conn.commit()


# ----- login sessions ----------------------------------------------------------

def start_session(conn, user_id, days):
    """Create a login session and return the raw token (only its hash is stored)."""
    token = new_token()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now.isoformat(),))
    conn.execute("INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                 (hash_token(token), user_id, (now + timedelta(days=days)).isoformat()))
    conn.commit()
    return token


def user_for_token(conn, token):
    if not token or not isinstance(token, str):
        return None
    try:
        token_hash = hash_token(token)
    except UnicodeEncodeError:
        return None
    return conn.execute(
        "SELECT u.* FROM auth_sessions a JOIN users u ON u.id = a.user_id "
        "WHERE a.token_hash = ? AND a.expires_at > ?", (token_hash, now_iso())).fetchone()


def end_session(conn, token):
    if token and isinstance(token, str):
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (hash_token(token),))
        conn.commit()
