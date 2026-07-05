"""Health check endpoint reporting dependency availability."""

from fastapi import APIRouter

from app.core.config import settings
from app.core.elasticsearch_client import get_es
from app.core.database import engine
from app.core.redis_client import get_redis
from app.schemas.common import HealthDependency, HealthResponse
from sqlalchemy import text

router = APIRouter(tags=["health"])


def _check_postgres() -> bool:
    """Return whether PostgreSQL accepts a trivial query.

    :returns: ``True`` if the database is reachable, otherwise ``False``.
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def _check_elasticsearch() -> bool:
    """Return whether Elasticsearch responds to a ping.

    :returns: ``True`` if Elasticsearch is reachable, otherwise ``False``.
    """
    try:
        return bool(get_es().ping())
    except Exception:
        return False


def _check_redis() -> bool:
    """Return whether Redis responds to a ping.

    :returns: ``True`` if Redis is reachable, otherwise ``False``.
    """
    try:
        return bool(get_redis().ping())
    except Exception:
        return False


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report overall application health and per-dependency availability.

    :returns: A :class:`HealthResponse`; ``status`` is ``"ok"`` when every
        dependency is reachable, otherwise ``"degraded"``.
    """
    dependencies = [
        HealthDependency(name="postgres", available=_check_postgres()),
        HealthDependency(name="elasticsearch", available=_check_elasticsearch()),
        HealthDependency(name="redis", available=_check_redis()),
    ]
    overall = "ok" if all(dep.available for dep in dependencies) else "degraded"
    return HealthResponse(
        status=overall, version=settings.app_version, dependencies=dependencies
    )
