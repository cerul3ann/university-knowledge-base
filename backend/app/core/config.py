"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Development fallbacks used only when the corresponding variable is absent or
# blank. They keep the local prototype and the test suite bootable even when an
# older ``.env`` predates these settings; production must supply real values.
_DEFAULT_JWT_SECRET_KEY = "insecure-development-secret-change-me"
_DEFAULT_JWT_ALGORITHM = "HS256"
_DEFAULT_JWT_EXPIRE_MINUTES = 60


class Settings(BaseSettings):
    """Runtime settings read from environment variables or an ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "University Knowledge Search"
    app_version: str = "1.0.0"
    debug: bool = False
    testing: bool = False

    database_url: str = (
        "postgresql+psycopg://app:app@postgres:5432/knowledge"
    )

    elasticsearch_url: str = "http://elasticsearch:9200"
    elasticsearch_index: str = "documents"

    redis_url: str = "redis://redis:6379/0"
    search_cache_ttl: int = 300

    upload_dir: str = "/app/uploads"
    max_upload_size: int = 20 * 1024 * 1024
    allowed_extensions: tuple[str, ...] = ("pdf", "docx")

    chunk_size: int = 1000
    chunk_overlap: int = 100

    # Authentication. The secret must be provided through the environment in
    # any real deployment; the defaults below exist only so the test suite and
    # local prototype can boot without extra setup. Blank values (which an older
    # ``.env`` or an unset Compose variable can produce) are treated as absent
    # so the backend never crashes with an obscure parsing error at startup.
    jwt_secret_key: str = _DEFAULT_JWT_SECRET_KEY
    jwt_algorithm: str = _DEFAULT_JWT_ALGORITHM
    jwt_expire_minutes: int = _DEFAULT_JWT_EXPIRE_MINUTES

    @field_validator("jwt_secret_key", mode="before")
    @classmethod
    def _fallback_secret_key(cls, value: object) -> object:
        """Use the development secret when the value is missing or blank."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return _DEFAULT_JWT_SECRET_KEY
        return value

    @field_validator("jwt_algorithm", mode="before")
    @classmethod
    def _fallback_algorithm(cls, value: object) -> object:
        """Use the default algorithm when the value is missing or blank."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return _DEFAULT_JWT_ALGORITHM
        return value

    @field_validator("jwt_expire_minutes", mode="before")
    @classmethod
    def _fallback_expire_minutes(cls, value: object) -> object:
        """Use the default token lifetime when the value is missing or blank.

        Prevents a blank ``JWT_EXPIRE_MINUTES`` (empty string) from failing
        integer parsing and taking the whole application down at startup.
        """
        if value is None or (isinstance(value, str) and not value.strip()):
            return _DEFAULT_JWT_EXPIRE_MINUTES
        return value

    backend_cors_origins: str = "http://localhost:5173,http://localhost"

    @property
    def cors_origins(self) -> list[str]:
        """Parse the comma-separated CORS origins into a list.

        :returns: A list of allowed origin strings.
        """
        return [
            origin.strip()
            for origin in self.backend_cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance.

    :returns: The singleton settings object for the running process.
    """
    return Settings()


settings = get_settings()
