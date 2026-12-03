"""Password hashing, session tokens and login throttling. Standard library only."""
import hashlib
import hmac
import secrets
import time

from backend.errors import AppError

_ALGORITHM = "pbkdf2_sha256"


def hash_password(password, salt_hex, iterations):
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt_hex), iterations)
    return f"{_ALGORITHM}${iterations}${digest.hex()}"


def verify_password(password, salt_hex, stored):
    """True if the password matches. Never raises on malformed input."""
    try:
        algorithm, iterations, _ = stored.split("$")
        if algorithm != _ALGORITHM:
            return False
        expected = hash_password(password, salt_hex, int(iterations))
    except (ValueError, TypeError, AttributeError, UnicodeEncodeError):
        return False
    return hmac.compare_digest(expected, stored)


def new_salt():
    return secrets.token_hex(16)


def new_token():
    return secrets.token_urlsafe(32)


def hash_token(token):
    """Only this hash is stored in the database, never the token itself."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class LoginThrottle:
    """Blocks a username after repeated failures (in memory, per process)."""

    def __init__(self, max_failures=5, window_seconds=300, clock=time.monotonic):
        self.max_failures = max_failures
        self.window = window_seconds
        self._clock = clock
        self._failures = {}

    def _recent(self, key):
        cutoff = self._clock() - self.window
        recent = [t for t in self._failures.get(key, []) if t > cutoff]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def check(self, key):
        if len(self._recent(key)) >= self.max_failures:
            raise AppError(429, "too_many_attempts",
                           "Too many failed attempts. Please wait a few minutes and try again.")

    def failure(self, key):
        self._recent(key)
        self._failures.setdefault(key, []).append(self._clock())

    def success(self, key):
        self._failures.pop(key, None)
