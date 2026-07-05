"""Full-text search against Elasticsearch with Redis caching."""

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
    """Build a deterministic Redis key for a user's normalized query.

    The owner id is part of the key so cached results never leak between users.
    The optional document id and source page are included as well, so a query
    scoped to a single document or a single page is cached separately from the
    same query across all documents/pages.

    :param owner_id: UUID of the user running the search.
    :param query: Normalized (lower-cased, stripped) search query.
    :param page: Requested page number.
    :param limit: Page size.
    :param document_id: Optional UUID of the document the search is limited to.
    :param source_page: Optional source page number the search is limited to.
    :returns: A namespaced cache key.
    """
    scope = document_id or "*"
    page_scope = source_page if source_page is not None else "*"
    raw = f"{owner_id}|{scope}|{page_scope}|{query}|{page}|{limit}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return f"{_CACHE_PREFIX}{digest}"


def invalidate_search_cache(prefix: str | None = None) -> None:
    """Drop cached search results whose key starts with ``prefix``.

    Called after a document is indexed or deleted so subsequent searches reflect
    the updated corpus. By default every search cache entry is cleared. An
    explicit ``prefix`` narrows the sweep to a single namespace, which lets an
    integration test invalidate only its own keys without touching real users'
    cache.

    :param prefix: Key prefix to match; defaults to the global search namespace.
    """
    pattern = f"{prefix or _CACHE_PREFIX}*"
    try:
        redis = get_redis()
        keys = list(redis.scan_iter(match=pattern))
        if keys:
            redis.delete(*keys)
    except Exception:
        # Cache invalidation failures must never break the upload flow.
        pass


def _build_filter(
    owner_id: str,
    document_id: str | None,
    source_page: int | None = None,
):
    """Build the Elasticsearch filter clause enforcing data isolation.

    The owner filter is always applied so a user never sees another user's
    documents. When a document id is supplied the search is additionally limited
    to that single document, and when a source page is supplied it is limited to
    chunks from that page.

    :param owner_id: UUID of the user running the search.
    :param document_id: Optional UUID of a single document to search within.
    :param source_page: Optional source page number to search within.
    :returns: A single term filter, or a list of term filters when scoped.
    """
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
    """Execute the Elasticsearch query and map hits to the response schema.

    Results are restricted to chunks owned by the current user via a filter on
    ``owner_id``, so one user never sees another user's documents. When a
    document id is given, results are further limited to that document; when a
    source page is given, they are limited to that page.

    :param owner_id: UUID of the user running the search.
    :param query: Raw search query.
    :param page: 1-based page number.
    :param limit: Page size.
    :param document_id: Optional UUID of a single document to search within.
    :param source_page: Optional source page number to search within.
    :returns: A populated :class:`SearchResponse`.
    """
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
    """Run a cached, paginated full-text search and record it in history.

    The query is normalized before being used as a cache key. Results are
    cached in Redis for :data:`settings.search_cache_ttl` seconds and scoped to
    the current user. When ``document_id`` or ``source_page`` is provided the
    search is narrowed accordingly and cached under a separate key.

    :param db: Active database session for writing the search history record.
    :param owner_id: UUID of the user running the search.
    :param query: User-supplied search query (must be non-empty).
    :param page: 1-based page number.
    :param limit: Number of results per page.
    :param document_id: Optional UUID of a single document to search within.
    :param source_page: Optional source page number to search within.
    :returns: A :class:`SearchResponse` with results and pagination metadata.
    """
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
    """Persist an executed query into the search history table.

    :param db: Active database session.
    :param user_id: UUID of the user that ran the query.
    :param query: The original (trimmed) query string.
    :param results_count: Total number of matches found.
    """
    record = SearchHistory(
        user_id=user_id, query=query, results_count=results_count
    )
    db.add(record)
    db.commit()


def get_history(db: Session, user_id: str, limit: int = 10) -> list[SearchHistory]:
    """Return the most recent search queries for a single user.

    :param db: Active database session.
    :param user_id: UUID of the user whose history is requested.
    :param limit: Maximum number of records to return.
    :returns: Search history records ordered from newest to oldest.
    """
    return (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.created_at.desc())
        .limit(limit)
        .all()
    )


def get_history_for_export(db: Session, user_id: str) -> list[SearchHistory]:
    """Return the full search history of a single user for CSV export.

    Unlike :func:`get_history` this is not capped, so the export contains every
    recorded query of the current user (and only that user).

    :param db: Active database session.
    :param user_id: UUID of the user whose history is exported.
    :returns: All of the user's search history records, newest first.
    """
    return (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.created_at.desc())
        .all()
    )


def get_suggestions(
    db: Session, user_id: str, prefix: str, limit: int = 5
) -> list[str]:
    """Return up to ``limit`` recent unique queries matching a prefix.

    Suggestions are drawn only from the current user's own search history via a
    case-insensitive prefix match, freshest first, with duplicates removed. This
    endpoint is read-only and never records a new history entry. An empty prefix
    yields an empty list.

    :param db: Active database session.
    :param user_id: UUID of the user requesting suggestions.
    :param prefix: The typed prefix to match against past queries.
    :param limit: Maximum number of unique suggestions to return.
    :returns: A list of matching past queries, most recent first, deduplicated.
    """
    normalized = prefix.strip()
    if not normalized:
        return []

    # Escape LIKE wildcards so a literal % or _ in the prefix is matched as text.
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
