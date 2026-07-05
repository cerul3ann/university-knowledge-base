"""Search and search-history endpoints."""

import csv
import io
import time

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import ValidationError
from app.core.metrics import SEARCH_ERRORS, SEARCH_LATENCY, SEARCH_REQUESTS
from app.models import User
from app.schemas.search import (
    SearchHistoryItem,
    SearchResponse,
    SearchSuggestions,
)
from app.services import document_service, search_service

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.get("", response_model=SearchResponse, summary="Поиск по документам")
def search(
    q: str = Query(..., description="Поисковый запрос"),
    page: int = Query(1, ge=1, description="Номер страницы"),
    limit: int = Query(10, ge=1, le=100, description="Результатов на страницу"),
    document_id: str | None = Query(
        None,
        description=(
            "Необязательный UUID документа: если задан, поиск выполняется "
            "только по этому документу текущего пользователя"
        ),
    ),
    source_page: int | None = Query(
        None,
        ge=1,
        description=(
            "Необязательный номер страницы источника: если задан, поиск "
            "ограничивается чанками с этой страницы (дополнительная функция)"
        ),
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchResponse:
    """Run a paginated full-text search over the current user's chunks.

    :param q: Search query; must not be empty.
    :param page: 1-based page number.
    :param limit: Number of results per page (default 10).
    :param document_id: Optional document UUID to restrict the search to a
        single document owned by the current user.
    :param source_page: Optional source page number (>= 1) to restrict the
        search to chunks from that page; works with or without ``document_id``.
    :param db: Database session dependency.
    :param current_user: The authenticated user; search is scoped to them.
    :returns: Search results with pagination metadata; an empty result list is
        a successful response, not an error.
    :raises ValidationError: When ``q`` is empty or whitespace.
    :raises NotFoundError: When ``document_id`` is set but the document does not
        belong to the current user.
    """
    if not q or not q.strip():
        raise ValidationError("Параметр запроса 'q' не может быть пустым")

    if document_id is not None:
        # Verify ownership before searching; a foreign document yields 404.
        document_service.get_owned_document(db, current_user.id, document_id)

    SEARCH_REQUESTS.inc()
    start = time.perf_counter()
    try:
        response = search_service.search(
            db,
            current_user.id,
            q,
            page=page,
            limit=limit,
            document_id=document_id,
            source_page=source_page,
        )
    except Exception:
        SEARCH_ERRORS.inc()
        raise
    finally:
        SEARCH_LATENCY.observe(time.perf_counter() - start)
    return response


@router.get(
    "/history",
    response_model=list[SearchHistoryItem],
    summary="История поиска",
)
def search_history(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SearchHistoryItem]:
    """Return the current user's most recent search queries.

    :param limit: Maximum number of history records to return.
    :param db: Database session dependency.
    :param current_user: The authenticated user; history is scoped to them.
    :returns: Recent search history entries for the user, newest first.
    """
    history = search_service.get_history(db, current_user.id, limit=limit)
    return [SearchHistoryItem.model_validate(item) for item in history]


@router.get(
    "/history/export",
    summary="Экспорт истории поиска в CSV",
    response_class=Response,
)
def export_search_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Export the current user's full search history as a CSV file.

    The CSV has a header row (``query,created_at,results_count``) and only the
    current user's records. It is encoded as UTF-8 with a BOM so Excel opens
    Cyrillic text correctly, and it is generated in memory (no temporary file
    is written to disk). Only display fields are exported — never tokens,
    owner ids or password hashes.

    :param db: Database session dependency.
    :param current_user: The authenticated user; export is scoped to them.
    :returns: A ``text/csv`` response with a Content-Disposition attachment.
    """
    records = search_service.get_history_for_export(db, current_user.id)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["query", "created_at", "results_count"])
    for record in records:
        writer.writerow(
            [
                record.query,
                record.created_at.isoformat(),
                record.results_count,
            ]
        )

    # Prepend a UTF-8 BOM so spreadsheet apps detect the encoding automatically.
    payload = b"\xef\xbb\xbf" + buffer.getvalue().encode("utf-8")
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="search_history.csv"',
        },
    )


@router.get(
    "/suggestions",
    response_model=SearchSuggestions,
    summary="Подсказки из личной истории поиска",
)
def search_suggestions(
    q: str = Query("", description="Префикс запроса для подсказок"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchSuggestions:
    """Return up to five of the user's own recent queries matching a prefix.

    Suggestions come only from the current user's history via a case-insensitive
    prefix match, newest first, without duplicates. An empty prefix returns an
    empty list. This endpoint is read-only and never records a search.

    :param q: The typed prefix; an empty or whitespace value yields no items.
    :param db: Database session dependency.
    :param current_user: The authenticated user; suggestions are scoped to them.
    :returns: A :class:`SearchSuggestions` payload with the matching queries.
    """
    items = search_service.get_suggestions(db, current_user.id, q, limit=5)
    return SearchSuggestions(items=items)
