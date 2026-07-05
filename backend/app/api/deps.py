from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ERROR_CODE_INVALID_TOKEN, AuthError
from app.core.security import decode_access_token
from app.models import User

_SESSION_EXPIRED_MESSAGE = "Сессия истекла или была отозвана. Войдите в систему снова."

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AuthError("Требуется авторизация", code=ERROR_CODE_INVALID_TOKEN)

    claims = decode_access_token(credentials.credentials)
    if claims is None:
        raise AuthError(_SESSION_EXPIRED_MESSAGE, code=ERROR_CODE_INVALID_TOKEN)

    user = db.get(User, claims.subject)
    if user is None:
        raise AuthError(_SESSION_EXPIRED_MESSAGE, code=ERROR_CODE_INVALID_TOKEN)
    if claims.token_version != user.token_version:
        raise AuthError(_SESSION_EXPIRED_MESSAGE, code=ERROR_CODE_INVALID_TOKEN)
    return user
