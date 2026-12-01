"""Authentication: registration, login, sessions. Uses only the standard library
for cryptography. Session lookups go through our own HashTable, backed by the
database so sessions survive a server restart."""
import hashlib
import hmac
import secrets
import threading
from datetime import datetime, timedelta, timezone

from backend.models.user import User, validate_password, validate_username
from backend.structures.hash_table import HashTable

DEFAULT_ITERATIONS = 600_000        # PBKDF2-HMAC-SHA256; re-check OWASP guidance at deployment
SESSION_DAYS = 7
_ALGORITHM = "pbkdf2_sha256"


class InvalidCredentialsError(Exception):
    """Wrong username or password. The message never says which one was wrong."""


def hash_password(password, salt_hex, iterations):
    """Return 'pbkdf2_sha256$<iterations>$<hex digest>'."""
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt_hex), iterations)
    return f"{_ALGORITHM}${iterations}${digest.hex()}"


def verify_password(password, salt_hex, stored):
    """True if the password matches the stored hash. Never raises on bad input."""
    try:
        algorithm, iterations, _ = stored.split("$")
        if algorithm != _ALGORITHM:
            return False
        expected = hash_password(password, salt_hex, int(iterations))
    except (ValueError, TypeError, AttributeError):
        return False
    return hmac.compare_digest(expected, stored)


def hash_token(token):
    """SHA-256 of a session token; only this hash is stored, never the token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthService:
    def __init__(self, user_repository, session_repository,
                 iterations=DEFAULT_ITERATIONS, now=None, session_days=SESSION_DAYS):
        self._users = user_repository
        self._sessions = session_repository
        self._iterations = iterations
        self._now_fn = now or (lambda: datetime.now(timezone.utc))
        self._session_days = session_days
        self._cache = HashTable()              # token_hash -> (User, expires datetime)
        self._lock = threading.Lock()
        # Used to spend the same time on unknown usernames as on wrong passwords.
        self._dummy_salt = secrets.token_hex(16)
        self._dummy_hash = hash_password("not-a-real-password", self._dummy_salt, iterations)

    def _now(self):
        """Current UTC time without microseconds, so stored timestamps compare as text."""
        return self._now_fn().replace(microsecond=0)

    def register(self, username, password):
        """Create an account and return the User.

        Raises ValidationError (bad input) or UsernameTakenError (duplicate, any case).
        """
        validate_username(username)
        validate_password(password)
        salt = secrets.token_hex(16)
        password_hash = hash_password(password, salt, self._iterations)
        user_id = self._users.create(username, password_hash, salt,
                                     self._now().date().isoformat())
        return User(user_id, username)

    def login(self, username, password):
        """Check the credentials and return a new session token.

        Raises InvalidCredentialsError for any failure, with the same message.
        """
        record = None
        if isinstance(username, str) and isinstance(password, str):
            record = self._users.find_by_username(username)
        if record is None:
            verify_password(password if isinstance(password, str) else "",
                            self._dummy_salt, self._dummy_hash)
            raise InvalidCredentialsError("invalid username or password")
        if not verify_password(password, record.salt, record.password_hash):
            raise InvalidCredentialsError("invalid username or password")

        token = secrets.token_urlsafe(32)
        token_hash = hash_token(token)
        now = self._now()
        expires = now + timedelta(days=self._session_days)
        with self._lock:
            self._sessions.delete_expired(now.isoformat())
            self._sessions.create(token_hash, record.id, expires.isoformat())
            self._cache.put(token_hash, (User(record.id, record.username), expires))
        return token

    def user_for_token(self, token):
        """The User who owns this session token, or None if it is unknown or expired."""
        token_hash = self._safe_hash(token)
        if token_hash is None:
            return None
        with self._lock:
            entry = self._cache.get(token_hash)
            if entry is None:
                entry = self._load_session(token_hash)
                if entry is None:
                    return None
                self._cache.put(token_hash, entry)
            user, expires = entry
            if expires <= self._now():
                self._forget(token_hash)
                return None
            return user

    def logout(self, token):
        """End a session. An unknown token is not an error."""
        token_hash = self._safe_hash(token)
        if token_hash is None:
            return
        with self._lock:
            self._forget(token_hash)

    @staticmethod
    def _safe_hash(token):
        if not isinstance(token, str) or not token:
            return None
        try:
            return hash_token(token)
        except UnicodeEncodeError:
            return None

    def _load_session(self, token_hash):
        session = self._sessions.find(token_hash)
        if session is None:
            return None
        record = self._users.find_by_id(session.user_id)
        if record is None:
            return None
        return (User(record.id, record.username), datetime.fromisoformat(session.expires_at))

    def _forget(self, token_hash):
        """Remove a session from the database and the cache. The lock must be held."""
        self._sessions.delete(token_hash)
        if token_hash in self._cache:
            self._cache.remove(token_hash)