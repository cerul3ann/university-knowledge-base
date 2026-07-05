"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.api import auth, documents, health, search
from app.core.config import settings
from app.core.database import init_db
from app.core.elasticsearch_client import ensure_index
from app.core.errors import register_error_handlers

logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create database tables and the Elasticsearch index on startup.

    Skipped in test mode (``TESTING=true``) so the suite never touches real
    PostgreSQL or Elasticsearch.
    """
    if settings.testing:
        yield
        return
    try:
        init_db()
    except Exception as exc:  # pragma: no cover - depends on live database
        logger.warning("Database initialisation failed: %s", exc)
    try:
        ensure_index()
    except Exception as exc:  # pragma: no cover - depends on live Elasticsearch
        logger.warning("Elasticsearch index initialisation failed: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Интеллектуальная поисковая система по внутренней базе знаний "
        "университета: загрузка PDF/DOCX, индексация в Elasticsearch и "
        "полнотекстовый поиск с подсветкой совпадений."
    ),
    lifespan=lifespan,
)

# The official assignment requires OpenAPI 3.0; pin the emitted schema version.
app.openapi_version = "3.0.3"

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(search.router)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    """Expose Prometheus metrics in the text exposition format.

    :returns: A plain-text response with the current metric values.
    """
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
