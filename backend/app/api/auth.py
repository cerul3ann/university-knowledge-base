from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenResponse,
    UsernameChangeRequest,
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
    user = auth_service.register_user(db, payload.username, payload.password)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenResponse, summary="Вход")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.authenticate_user(db, payload.username, payload.password)
    token = auth_service.issue_access_token(user)
    return TokenResponse(access_token=token, user=UserSummary.model_validate(user))


@router.get("/me", response_model=UserResponse, summary="Текущий пользователь")
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch(
    "/profile",
    response_model=UserResponse,
    summary="Изменить отображаемое имя",
)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = auth_service.update_display_name(
        db, current_user, payload.display_name
    )
    return UserResponse.model_validate(user)


@router.patch(
    "/username",
    response_model=UserResponse,
    summary="Изменить имя пользователя",
)
def change_username(
    payload: UsernameChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = auth_service.change_username(
        db, current_user, payload.new_username, payload.current_password
    )
    return UserResponse.model_validate(user)


@router.patch(
    "/password",
    response_model=UserResponse,
    summary="Изменить пароль",
)
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = auth_service.change_password(
        db, current_user, payload.current_password, payload.new_password
    )
    return UserResponse.model_validate(user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Выход",
)
def logout(_: User = Depends(get_current_user)) -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)
