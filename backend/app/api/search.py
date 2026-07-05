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
    if not q or not q.strip():
        raise ValidationError("Параметр запроса 'q' не может быть пустым")

    if document_id is not None:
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
    items = search_service.get_suggestions(db, current_user.id, q, limit=5)
    return SearchSuggestions(items=items)
