"""Tests for settings resilience against missing or blank JWT variables."""

from app.core.config import (
    _DEFAULT_JWT_ALGORITHM,
    _DEFAULT_JWT_EXPIRE_MINUTES,
    _DEFAULT_JWT_SECRET_KEY,
    Settings,
)


def test_blank_jwt_env_falls_back_to_defaults():
    """Blank JWT variables must not crash startup; defaults are applied."""
    settings = Settings(
        jwt_secret_key="",
        jwt_algorithm="",
        jwt_expire_minutes="",
    )
    assert settings.jwt_secret_key == _DEFAULT_JWT_SECRET_KEY
    assert settings.jwt_algorithm == _DEFAULT_JWT_ALGORITHM
    assert settings.jwt_expire_minutes == _DEFAULT_JWT_EXPIRE_MINUTES


def test_whitespace_jwt_expire_falls_back_to_default():
    """A whitespace-only lifetime is treated as absent rather than an error."""
    settings = Settings(jwt_expire_minutes="   ")
    assert settings.jwt_expire_minutes == _DEFAULT_JWT_EXPIRE_MINUTES


def test_valid_jwt_env_is_respected():
    """Explicit, valid JWT values override the defaults as-is."""
    settings = Settings(
        jwt_secret_key="a-real-secret",
        jwt_algorithm="HS512",
        jwt_expire_minutes="30",
    )
    assert settings.jwt_secret_key == "a-real-secret"
    assert settings.jwt_algorithm == "HS512"
    assert settings.jwt_expire_minutes == 30
