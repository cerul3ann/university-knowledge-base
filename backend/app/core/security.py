from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import bcrypt
import jwt

from app.core.config import settings


class TokenClaims(NamedTuple):
    subject: str
    token_version: int


# bcrypt only considers the first 72 bytes; reject longer input instead of silently truncating.
MAX_PASSWORD_BYTES = 72


def password_byte_length(password: str) -> int:
    return len(password.encode("utf-8"))


def is_password_within_byte_limit(password: str) -> bool:
    return password_byte_length(password) <= MAX_PASSWORD_BYTES


def hash_password(password: str) -> str:
    if not is_password_within_byte_limit(password):
        raise ValueError(
            f"Password exceeds the {MAX_PASSWORD_BYTES}-byte bcrypt limit"
        )
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not is_password_within_byte_limit(password):
        return False
    try:
        return bcrypt.checkpw(
            password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except ValueError:
        return False


def create_access_token(subject: str, token_version: int = 0) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_expire_minutes
    )
    payload = {"sub": subject, "ver": token_version, "exp": expire}
    return jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> TokenClaims | None:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError:
        return None
    subject = payload.get("sub")
    if not isinstance(subject, str):
        return None
    version = payload.get("ver", 0)
    if not isinstance(version, int) or isinstance(version, bool):
        version = 0
    return TokenClaims(subject=subject, token_version=version)
