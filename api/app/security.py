"""Passwords (Argon2id) and access tokens (JWT, HS256)."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.config import settings

PASSWORD_MIN = 15  # NIST SP 800-63B-4: length instead of composition rules
PASSWORD_MAX = 128

_hasher = PasswordHash((Argon2Hasher(),))

# Checked when the e-mail is unknown, so a wrong e-mail takes as long as a
# wrong password and the response does not reveal which accounts exist (SEC-03).
DUMMY_HASH = _hasher.hash("dummy-password-that-nobody-uses-0000")

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _hasher.verify(password, DUMMY_HASH)
        return False
    try:
        return _hasher.verify(password, password_hash)
    except Exception:  # a broken hash in the DB is just "wrong password"
        return False


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    lifetime = settings.access_token_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(seconds=lifetime),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM), lifetime


def decode_access_token(token: str) -> int | None:
    """Returns the user id, or None for a bad, forged or expired token."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError):
        return None
