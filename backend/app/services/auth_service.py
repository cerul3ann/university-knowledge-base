from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import (
    ERROR_CODE_INVALID_CURRENT_PASSWORD,
    AuthError,
    ConflictError,
    UnprocessableEntityError,
)
from app.core.security import (
    MAX_PASSWORD_BYTES,
    create_access_token,
    hash_password,
    is_password_within_byte_limit,
    verify_password,
)
from app.models import User
from app.models.user import DISPLAY_NAME_MAX_LENGTH

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 50
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def _validate_username(username: str) -> None:
    if not (USERNAME_MIN_LENGTH <= len(username) <= USERNAME_MAX_LENGTH):
        raise UnprocessableEntityError(
            "Имя пользователя должно содержать от 3 до 50 символов"
        )


def _validate_password(password: str) -> None:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise UnprocessableEntityError(
            "Пароль должен содержать не менее 8 символов"
        )
    if len(password) > PASSWORD_MAX_LENGTH:
        raise UnprocessableEntityError(
            "Пароль должен содержать не более 128 символов"
        )
    # bcrypt only hashes the first 72 bytes; reject longer to avoid truncation.
    if not is_password_within_byte_limit(password):
        raise UnprocessableEntityError(
            f"Пароль не должен превышать {MAX_PASSWORD_BYTES} байта в UTF-8"
        )


def _validate_credentials(username: str, password: str) -> None:
    _validate_username(username)
    _validate_password(password)


def register_user(db: Session, username: str, password: str) -> User:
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
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("Неверное имя пользователя или пароль")
    return user


def issue_access_token(user: User) -> str:
    return create_access_token(user.id, user.token_version)


def update_display_name(db: Session, user: User, display_name: str) -> User:
    cleaned = display_name.strip()
    if len(cleaned) > DISPLAY_NAME_MAX_LENGTH:
        raise UnprocessableEntityError(
            f"Отображаемое имя должно содержать не более "
            f"{DISPLAY_NAME_MAX_LENGTH} символов"
        )
    user.display_name = cleaned or None
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def change_username(
    db: Session, user: User, new_username: str, current_password: str
) -> User:
    if not verify_password(current_password, user.password_hash):
        raise AuthError(
            "Неверный текущий пароль", code=ERROR_CODE_INVALID_CURRENT_PASSWORD
        )

    new_username = new_username.strip()
    _validate_username(new_username)

    if new_username == user.username:
        raise UnprocessableEntityError(
            "Новое имя пользователя совпадает с текущим"
        )

    existing = db.scalar(select(User).where(User.username == new_username))
    if existing is not None:
        raise ConflictError("Пользователь с таким именем уже существует")

    user.username = new_username
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def change_password(
    db: Session, user: User, current_password: str, new_password: str
) -> User:
    if not verify_password(current_password, user.password_hash):
        raise AuthError(
            "Неверный текущий пароль", code=ERROR_CODE_INVALID_CURRENT_PASSWORD
        )

    _validate_password(new_password)

    if verify_password(new_password, user.password_hash):
        raise UnprocessableEntityError(
            "Новый пароль должен отличаться от текущего"
        )

    user.password_hash = hash_password(new_password)
    user.token_version += 1
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
