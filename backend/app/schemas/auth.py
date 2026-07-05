"""Pydantic schemas for the authentication endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    """Payload for creating a new account.

    Length constraints are enforced in :mod:`app.services.auth_service` so that
    invalid input yields an HTTP 422 with a clear, localized message instead of
    a raw schema-validation error.
    """

    username: str
    password: str


class LoginRequest(BaseModel):
    """Payload for authenticating an existing account."""

    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Safe representation of a user; never exposes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    created_at: datetime


class UserSummary(BaseModel):
    """Minimal user identity embedded in the login response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str


class TokenResponse(BaseModel):
    """Access token returned after a successful login."""

    access_token: str
    token_type: str = "bearer"
    user: UserSummary
