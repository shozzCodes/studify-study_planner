"""Users and login sessions."""
from datetime import datetime, timedelta, timezone

from psycopg.errors import UniqueViolation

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
        row = conn.execute(
            "INSERT INTO users (username, password_hash, salt, display_name, created_at) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (username, password_hash, salt, display_name or username, now_iso())).fetchone()
    except UniqueViolation:           # the unique index on lower(username)
        raise AppError(409, "username_taken", "That username is already taken.",
                       {"username": "That username is already taken."}) from None
    return row["id"]


def by_username(conn, username):
    return conn.execute("SELECT * FROM users WHERE lower(username) = lower(%s)",
                        (username,)).fetchone()


def by_id(conn, user_id):
    return conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()


def update_settings(conn, user_id, changes):
    allowed = ("display_name",) + SETTING_KEYS
    pairs = [(key, value) for key, value in changes.items() if key in allowed]
    if pairs:
        sets = ", ".join(f"{key} = %s" for key, _ in pairs)
        conn.execute(f"UPDATE users SET {sets} WHERE id = %s",
                     [value for _, value in pairs] + [user_id])
    return by_id(conn, user_id)


def set_password(conn, user_id, password_hash, salt, keep_token=None):
    with conn.transaction():          # both changes happen, or neither does
        conn.execute("UPDATE users SET password_hash = %s, salt = %s WHERE id = %s",
                     (password_hash, salt, user_id))
        conn.execute("DELETE FROM auth_sessions WHERE user_id = %s AND token_hash != %s",
                     (user_id, hash_token(keep_token) if keep_token else ""))


# ----- login sessions ----------------------------------------------------------

def start_session(conn, user_id, days):
    """Create a login session and return the raw token (only its hash is stored)."""
    token = new_token()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    with conn.transaction():
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= %s", (now.isoformat(),))
        conn.execute("INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
                     (hash_token(token), user_id, (now + timedelta(days=days)).isoformat()))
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
        "WHERE a.token_hash = %s AND a.expires_at > %s", (token_hash, now_iso())).fetchone()


def end_session(conn, token):
    if token and isinstance(token, str):
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = %s", (hash_token(token),))
