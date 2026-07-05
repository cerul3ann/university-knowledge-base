"""Password hashing and JWT helpers used by the authentication layer."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings

# bcrypt truncates input silently at 72 bytes; guard against that instead of
# letting long passwords be accepted with only their prefix verified.
_BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt.

    :param password: The raw password provided by the user.
    :returns: A salted bcrypt hash safe to persist.
    """
    password_bytes = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Check a plaintext password against a stored bcrypt hash.

    :param password: The raw password provided at login.
    :param password_hash: The stored bcrypt hash.
    :returns: ``True`` when the password matches the hash.
    """
    password_bytes = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    try:
        return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
    except ValueError:
        # Malformed stored hash: treat as a failed verification.
        return False


def create_access_token(subject: str) -> str:
    """Create a signed JWT access token for a user id.

    :param subject: The user id placed in the ``sub`` claim.
    :returns: An encoded JWT string.
    """
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_expire_minutes
    )
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> str | None:
    """Decode a JWT access token and return its subject.

    :param token: The encoded JWT string.
    :returns: The user id from the ``sub`` claim, or ``None`` when the token is
        invalid or expired.
    """
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError:
        return None
    subject = payload.get("sub")
    if not isinstance(subject, str):
        return None
    return subject
