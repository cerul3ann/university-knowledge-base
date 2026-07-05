"""Business logic for user registration and authentication."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AuthError, ConflictError, UnprocessableEntityError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 50
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def _validate_credentials(username: str, password: str) -> None:
    """Validate registration input, raising a localized 422 on failure.

    :param username: Trimmed username to check.
    :param password: Raw password to check.
    :raises UnprocessableEntityError: When a field is out of the allowed range.
    """
    if not (USERNAME_MIN_LENGTH <= len(username) <= USERNAME_MAX_LENGTH):
        raise UnprocessableEntityError(
            "Имя пользователя должно содержать от 3 до 50 символов"
        )
    if len(password) < PASSWORD_MIN_LENGTH:
        raise UnprocessableEntityError(
            "Пароль должен содержать не менее 8 символов"
        )
    if len(password) > PASSWORD_MAX_LENGTH:
        raise UnprocessableEntityError(
            "Пароль должен содержать не более 128 символов"
        )


def register_user(db: Session, username: str, password: str) -> User:
    """Create a new user account.

    :param db: Database session.
    :param username: Desired unique username.
    :param password: Raw password; stored only as a secure hash.
    :returns: The created :class:`User`.
    :raises UnprocessableEntityError: When username or password is invalid (422).
    :raises ConflictError: When the username is already taken (HTTP 409).
    """
    username = username.strip()
    _validate_credentials(username, password)

    existing = db.scalar(select(User).where(User.username == username))
    if existing is not None:
        raise ConflictError("Пользователь с таким именем уже существует")

    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str) -> User:
    """Verify credentials and return the matching user.

    The error message is intentionally neutral so it never reveals whether the
    username exists.

    :param db: Database session.
    :param username: Submitted username.
    :param password: Submitted raw password.
    :returns: The authenticated :class:`User`.
    :raises AuthError: When the username is unknown or the password is wrong.
    """
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("Неверное имя пользователя или пароль")
    return user


def issue_access_token(user: User) -> str:
    """Create a signed access token for an authenticated user.

    :param user: The user to issue a token for.
    :returns: An encoded JWT access token.
    """
    return create_access_token(user.id)
