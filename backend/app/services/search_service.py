import hashlib

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.elasticsearch_client import ensure_index, get_es
from app.core.redis_client import get_redis
from app.models.search_history import SearchHistory
from app.schemas.search import SearchResponse, SearchResultItem

_CACHE_PREFIX = "search:"


def _cache_key(
    owner_id: str,
    query: str,
    page: int,
    limit: int,
    document_id: str | None = None,
    source_page: int | None = None,
) -> str:
    scope = document_id or "*"
    page_scope = source_page if source_page is not None else "*"
    raw = f"{owner_id}|{scope}|{page_scope}|{query}|{page}|{limit}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return f"{_CACHE_PREFIX}{digest}"


def invalidate_search_cache(prefix: str | None = None) -> None:
    pattern = f"{prefix or _CACHE_PREFIX}*"
    try:
        redis = get_redis()
        keys = list(redis.scan_iter(match=pattern))
        if keys:
            redis.delete(*keys)
    except Exception:
        pass


def _build_filter(
    owner_id: str,
    document_id: str | None,
    source_page: int | None = None,
):
    filters = [{"term": {"owner_id": owner_id}}]
    if document_id is not None:
        filters.append({"term": {"document_id": document_id}})
    if source_page is not None:
        filters.append({"term": {"page_number": source_page}})
    return filters[0] if len(filters) == 1 else filters


def _run_es_search(
    owner_id: str,
    query: str,
    page: int,
    limit: int,
    document_id: str | None = None,
    source_page: int | None = None,
) -> SearchResponse:
    ensure_index()
    es = get_es()
    offset = (page - 1) * limit
    body = {
        "from": offset,
        "size": limit,
        "query": {
            "bool": {
                "must": {
                    "multi_match": {
                        "query": query,
                        "fields": ["text"],
                    }
                },
                "filter": _build_filter(owner_id, document_id, source_page),
            }
        },
        "highlight": {
            "fields": {"text": {"number_of_fragments": 0}},
            "pre_tags": ["<mark>"],
            "post_tags": ["</mark>"],
        },
    }
    response = es.search(index=settings.elasticsearch_index, body=body)
    hits = response["hits"]
    total = hits["total"]["value"]

    results: list[SearchResultItem] = []
    for hit in hits["hits"]:
        source = hit["_source"]
        results.append(
            SearchResultItem(
                chunk_id=source["chunk_id"],
                file_name=source["file_name"],
                page=source["page_number"],
                text=source["text"],
                score=hit["_score"] or 0.0,
            )
        )

    total_pages = (total + limit - 1) // limit if limit else 0
    return SearchResponse(
        results=results,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


def search(
    db: Session,
    owner_id: str,
    query: str,
    page: int = 1,
    limit: int = 10,
    document_id: str | None = None,
    source_page: int | None = None,
) -> SearchResponse:
    normalized = query.strip().lower()
    key = _cache_key(owner_id, normalized, page, limit, document_id, source_page)

    cached_payload: str | None = None
    redis = None
    try:
        redis = get_redis()
        cached_payload = redis.get(key)
    except Exception:
        redis = None

    if cached_payload is not None:
        response = SearchResponse.model_validate_json(cached_payload)
    else:
        response = _run_es_search(
            owner_id, normalized, page, limit, document_id, source_page
        )
        if redis is not None:
            try:
                redis.setex(
                    key, settings.search_cache_ttl, response.model_dump_json()
                )
            except Exception:
                pass

    _record_history(db, owner_id, query.strip(), response.total)
    return response


def _record_history(
    db: Session, user_id: str, query: str, results_count: int
) -> None:
    record = SearchHistory(
        user_id=user_id, query=query, results_count=results_count
    )
    db.add(record)
    db.commit()


def get_history(db: Session, user_id: str, limit: int = 10) -> list[SearchHistory]:
    return (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.created_at.desc())
        .limit(limit)
        .all()
    )


def get_history_for_export(db: Session, user_id: str) -> list[SearchHistory]:
    return (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.created_at.desc())
        .all()
    )


def get_suggestions(
    db: Session, user_id: str, prefix: str, limit: int = 5
) -> list[str]:
    normalized = prefix.strip()
    if not normalized:
        return []

    escaped = (
        normalized.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    rows = (
        db.query(SearchHistory.query, SearchHistory.created_at)
        .filter(SearchHistory.user_id == user_id)
        .filter(SearchHistory.query.ilike(f"{escaped}%", escape="\\"))
        .order_by(SearchHistory.created_at.desc())
        .all()
    )

    seen: set[str] = set()
    suggestions: list[str] = []
    for query, _created_at in rows:
        lowered = query.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        suggestions.append(query)
        if len(suggestions) >= limit:
            break
    return suggestions
