"""Authentication endpoints: register, login, current user and logout."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    UserSummary,
)
from app.services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserResponse:
    """Create a new account.

    :param payload: Username and password for the new account.
    :param db: Database session dependency.
    :returns: Safe data for the created user (never the password hash).
    :raises ConflictError: If the username is already taken (HTTP 409).
    """
    user = auth_service.register_user(db, payload.username, payload.password)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenResponse, summary="Вход")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate and return a JWT access token.

    :param payload: Submitted username and password.
    :param db: Database session dependency.
    :returns: The access token and minimal user identity.
    :raises AuthError: On invalid credentials (HTTP 401, neutral message).
    """
    user = auth_service.authenticate_user(db, payload.username, payload.password)
    token = auth_service.issue_access_token(user)
    return TokenResponse(access_token=token, user=UserSummary.model_validate(user))


@router.get("/me", response_model=UserResponse, summary="Текущий пользователь")
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the currently authenticated user.

    :param current_user: The user resolved from the Bearer token.
    :returns: Safe data for the current user.
    """
    return UserResponse.model_validate(current_user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Выход",
)
def logout(_: User = Depends(get_current_user)) -> Response:
    """Log out the current session.

    JWTs are stateless, so there is no server-side revocation: the client
    simply discards the token. Requiring a valid token here keeps the endpoint
    consistent with the other protected routes.

    :param _: The authenticated user (ensures a valid token was supplied).
    :returns: An empty ``204 No Content`` response.
    """
    return Response(status_code=status.HTTP_204_NO_CONTENT)
