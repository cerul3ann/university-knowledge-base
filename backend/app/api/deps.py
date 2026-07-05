"""Shared API dependencies, including the authenticated-user resolver."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AuthError
from app.core.security import decode_access_token
from app.models import User

# ``auto_error=False`` lets us raise our own unified error envelope instead of
# FastAPI's default 403 body when the header is missing.
_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the current user from a Bearer JWT access token.

    :param credentials: Bearer credentials extracted from the request.
    :param db: Database session dependency.
    :returns: The authenticated :class:`User`.
    :raises AuthError: When the token is missing, invalid, expired, or points
        at a user that no longer exists (HTTP 401).
    """
    if credentials is None or not credentials.credentials:
        raise AuthError("Требуется авторизация")

    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise AuthError("Недействительный или просроченный токен")

    user = db.get(User, user_id)
    if user is None:
        raise AuthError("Недействительный или просроченный токен")
    return user
