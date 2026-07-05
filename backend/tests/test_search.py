"""Tests for the search endpoint, response format and history."""

import uuid
from unittest.mock import MagicMock, patch

from app.models.document import Document, DocumentStatus
from app.models.search_history import SearchHistory
from app.services.search_service import _cache_key
from tests.conftest import register_and_login


def _es_response(hits: list[dict], total: int) -> dict:
    """Build a fake Elasticsearch response body.

    :param hits: Pre-built hit dictionaries.
    :param total: Total number of matches to report.
    :returns: A dict mimicking the Elasticsearch search response shape.
    """
    return {"hits": {"total": {"value": total}, "hits": hits}}


def _hit(chunk_id: str, score: float) -> dict:
    """Build a single fake Elasticsearch hit.

    :param chunk_id: Chunk identifier for the hit.
    :param score: Relevance score.
    :returns: A hit dictionary.
    """
    return {
        "_score": score,
        "_source": {
            "chunk_id": chunk_id,
            "file_name": "lecture.pdf",
            "page_number": 2,
            "text": "Полнотекстовый поиск по документам",
            "document_id": "doc-1",
        },
    }


def test_search_response_format(client, fake_redis, auth_headers):
    """A successful search returns the documented JSON shape."""
    es = MagicMock()
    es.search.return_value = _es_response([_hit("doc-1_0", 1.5)], total=1)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        response = client.get(
            "/api/v1/search", params={"q": "поиск"}, headers=auth_headers
        )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["page"] == 1
    assert body["limit"] == 10
    assert body["total_pages"] == 1
    item = body["results"][0]
    assert set(item) == {"chunk_id", "file_name", "page", "text", "score"}
    assert item["page"] == 2


def test_search_empty_query_returns_400(client, auth_headers):
    """A blank query is rejected with HTTP 400."""
    response = client.get(
        "/api/v1/search", params={"q": "   "}, headers=auth_headers
    )
    assert response.status_code == 400
    assert "error" in response.json()


def test_search_no_results_is_success(client, fake_redis, auth_headers):
    """A query with no matches returns an empty list and HTTP 200."""
    es = MagicMock()
    es.search.return_value = _es_response([], total=0)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        response = client.get(
            "/api/v1/search",
            params={"q": "ничегонетакого"},
            headers=auth_headers,
        )
    assert response.status_code == 200
    assert response.json()["results"] == []


def test_search_is_recorded_in_history(client, fake_redis, db_session, auth_headers):
    """Executing a search writes a row into the search history table."""
    es = MagicMock()
    es.search.return_value = _es_response([_hit("doc-1_0", 2.0)], total=1)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        client.get("/api/v1/search", params={"q": "лекция"}, headers=auth_headers)

    history = db_session.query(SearchHistory).all()
    assert len(history) == 1
    assert history[0].query == "лекция"
    assert history[0].results_count == 1

    listed = client.get("/api/v1/search/history", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["query"] == "лекция"


def _create_document(db, owner_id: str) -> str:
    """Insert a ready document owned by a user and return its id.

    :param db: Active database session.
    :param owner_id: UUID of the owning user.
    :returns: The new document's id.
    """
    document_id = str(uuid.uuid4())
    db.add(
        Document(
            id=document_id,
            owner_id=owner_id,
            file_name="lecture.pdf",
            file_path=f"/tmp/{document_id}.pdf",
            file_type="pdf",
            status=DocumentStatus.READY,
        )
    )
    db.commit()
    return document_id


def test_search_within_own_document_filters_by_document_id(
    client, fake_redis, db_session
):
    """Searching within an owned document filters ES by document and owner."""
    headers = register_and_login(client, "doc_owner")
    owner_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    document_id = _create_document(db_session, owner_id)

    es = MagicMock()
    es.search.return_value = _es_response([_hit("doc-1_0", 1.5)], total=1)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        response = client.get(
            "/api/v1/search",
            params={"q": "поиск", "document_id": document_id},
            headers=headers,
        )

    assert response.status_code == 200
    body = es.search.call_args.kwargs["body"]
    filters = body["query"]["bool"]["filter"]
    terms = {list(f["term"].keys())[0]: list(f["term"].values())[0] for f in filters}
    assert terms["owner_id"] == owner_id
    assert terms["document_id"] == document_id


def test_search_within_foreign_document_returns_404(client, fake_redis, db_session):
    """Filtering by another user's document is rejected with HTTP 404."""
    headers_a = register_and_login(client, "doc_a")
    headers_b = register_and_login(client, "doc_b")
    id_a = client.get("/api/v1/auth/me", headers=headers_a).json()["id"]
    document_of_a = _create_document(db_session, id_a)

    es = MagicMock()
    es.search.return_value = _es_response([], total=0)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        # User B may not scope a search to a document owned by user A: the
        # response is 404 and Elasticsearch is never queried.
        response = client.get(
            "/api/v1/search",
            params={"q": "поиск", "document_id": document_of_a},
            headers=headers_b,
        )

    assert response.status_code == 404
    assert "error" in response.json()
    es.search.assert_not_called()


def test_cache_key_varies_with_document_id():
    """The Redis cache key differs for different document scopes."""
    owner = "user-1"
    all_docs = _cache_key(owner, "поиск", 1, 10, None)
    doc_a = _cache_key(owner, "поиск", 1, 10, "doc-a")
    doc_b = _cache_key(owner, "поиск", 1, 10, "doc-b")

    assert all_docs != doc_a
    assert doc_a != doc_b
    # The same inputs must still produce a stable, repeatable key.
    assert doc_a == _cache_key(owner, "поиск", 1, 10, "doc-a")


def test_search_pagination_metadata(client, fake_redis, auth_headers):
    """Pagination metadata is computed from total and limit."""
    es = MagicMock()
    es.search.return_value = _es_response([_hit("doc-1_0", 1.0)], total=25)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        response = client.get(
            "/api/v1/search",
            params={"q": "поиск", "page": 2, "limit": 10},
            headers=auth_headers,
        )
    body = response.json()
    assert body["total"] == 25
    assert body["page"] == 2
    assert body["total_pages"] == 3


# --------------------------------------------------------------------------- #
# Additional feature ДОП-04: page filter (source_page)
# --------------------------------------------------------------------------- #


def test_search_source_page_filters_es_query(client, fake_redis, auth_headers):
    """A source_page narrows the Elasticsearch filter to that page_number."""
    es = MagicMock()
    es.search.return_value = _es_response([_hit("doc-1_0", 1.5)], total=1)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        response = client.get(
            "/api/v1/search",
            params={"q": "поиск", "source_page": 3},
            headers=auth_headers,
        )

    assert response.status_code == 200
    filters = es.search.call_args.kwargs["body"]["query"]["bool"]["filter"]
    terms = {list(f["term"].keys())[0]: list(f["term"].values())[0] for f in filters}
    assert terms["page_number"] == 3


def test_cache_key_varies_with_source_page():
    """The Redis cache key differs for different source pages."""
    owner = "user-1"
    all_pages = _cache_key(owner, "поиск", 1, 10, None, None)
    page_2 = _cache_key(owner, "поиск", 1, 10, None, 2)
    page_3 = _cache_key(owner, "поиск", 1, 10, None, 3)

    assert all_pages != page_2
    assert page_2 != page_3
    assert page_2 == _cache_key(owner, "поиск", 1, 10, None, 2)


def test_search_source_page_in_foreign_document_returns_404(
    client, fake_redis, db_session
):
    """A source_page cannot bypass ownership of a foreign document."""
    headers_a = register_and_login(client, "sp_a")
    headers_b = register_and_login(client, "sp_b")
    id_a = client.get("/api/v1/auth/me", headers=headers_a).json()["id"]
    document_of_a = _create_document(db_session, id_a)

    es = MagicMock()
    es.search.return_value = _es_response([], total=0)
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        response = client.get(
            "/api/v1/search",
            params={
                "q": "поиск",
                "document_id": document_of_a,
                "source_page": 1,
            },
            headers=headers_b,
        )

    assert response.status_code == 404
    es.search.assert_not_called()


def test_search_invalid_source_page_is_rejected(client, auth_headers):
    """A non-positive source_page is rejected with a clear client error."""
    response = client.get(
        "/api/v1/search",
        params={"q": "поиск", "source_page": 0},
        headers=auth_headers,
    )
    # The app normalizes request-validation failures to 400; 422 is also valid.
    assert response.status_code in (400, 422)
    assert "error" in response.json()


# --------------------------------------------------------------------------- #
# Additional feature ДОП-05: CSV export of search history
# --------------------------------------------------------------------------- #


def _add_history(db, user_id: str, query: str, results_count: int = 1) -> None:
    """Insert a search history row for a user directly into the database."""
    db.add(
        SearchHistory(user_id=user_id, query=query, results_count=results_count)
    )
    db.commit()


def test_history_export_contains_only_own_records(client, db_session):
    """The CSV export includes the caller's queries and excludes others'."""
    headers_a = register_and_login(client, "csv_a")
    headers_b = register_and_login(client, "csv_b")
    id_a = client.get("/api/v1/auth/me", headers=headers_a).json()["id"]
    id_b = client.get("/api/v1/auth/me", headers=headers_b).json()["id"]
    _add_history(db_session, id_a, "запрос альфа", 2)
    _add_history(db_session, id_b, "запрос бета", 5)

    response = client.get("/api/v1/search/history/export", headers=headers_a)
    assert response.status_code == 200
    text = response.content.decode("utf-8-sig")
    assert "запрос альфа" in text
    assert "запрос бета" not in text


def test_history_export_headers_and_bom(client, db_session):
    """The export sets a CSV content type, BOM and attachment filename."""
    headers = register_and_login(client, "csv_meta")
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    _add_history(db_session, user_id, "единственный запрос", 1)

    response = client.get("/api/v1/search/history/export", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert "attachment" in response.headers["content-disposition"]
    assert "search_history.csv" in response.headers["content-disposition"]


def test_history_export_empty_history_has_header_only(client):
    """With no history the export is a valid CSV containing only the header."""
    headers = register_and_login(client, "csv_empty")
    response = client.get("/api/v1/search/history/export", headers=headers)
    assert response.status_code == 200
    rows = response.content.decode("utf-8-sig").strip().splitlines()
    assert rows == ["query,created_at,results_count"]


def test_history_export_requires_auth(client):
    """The export endpoint is protected by authentication."""
    assert client.get("/api/v1/search/history/export").status_code == 401


# --------------------------------------------------------------------------- #
# Additional feature ДОП-06: suggestions from personal history
# --------------------------------------------------------------------------- #


def test_suggestions_return_own_matching_queries(client, db_session):
    """Suggestions match the caller's own history by case-insensitive prefix."""
    headers = register_and_login(client, "sugg_owner")
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    _add_history(db_session, user_id, "документация проекта")
    _add_history(db_session, user_id, "документооборот")
    _add_history(db_session, user_id, "поиск по базе")

    response = client.get(
        "/api/v1/search/suggestions", params={"q": "докум"}, headers=headers
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert "документация проекта" in items
    assert "документооборот" in items
    assert "поиск по базе" not in items


def test_suggestions_exclude_other_users(client, db_session):
    """Another user's queries never appear in the caller's suggestions."""
    headers_a = register_and_login(client, "sugg_a")
    headers_b = register_and_login(client, "sugg_b")
    id_b = client.get("/api/v1/auth/me", headers=headers_b).json()["id"]
    _add_history(db_session, id_b, "секретный запрос")

    response = client.get(
        "/api/v1/search/suggestions", params={"q": "секрет"}, headers=headers_a
    )
    assert response.json()["items"] == []


def test_suggestions_empty_prefix_returns_empty(client, db_session):
    """An empty prefix yields no suggestions."""
    headers = register_and_login(client, "sugg_empty")
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    _add_history(db_session, user_id, "что-нибудь")

    response = client.get(
        "/api/v1/search/suggestions", params={"q": "   "}, headers=headers
    )
    assert response.json()["items"] == []


def test_suggestions_are_unique_and_capped_at_five(client, db_session):
    """At most five unique suggestions are returned, duplicates collapsed."""
    headers = register_and_login(client, "sugg_cap")
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    for index in range(8):
        _add_history(db_session, user_id, f"тема {index}")
    # A duplicate of an existing query must not create a second suggestion.
    _add_history(db_session, user_id, "тема 0")

    response = client.get(
        "/api/v1/search/suggestions", params={"q": "тема"}, headers=headers
    )
    items = response.json()["items"]
    assert len(items) == 5
    assert len(set(items)) == len(items)


def test_suggestions_do_not_record_history(client, db_session):
    """Requesting suggestions must not create a new search history row."""
    headers = register_and_login(client, "sugg_norecord")
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    _add_history(db_session, user_id, "исходный запрос")
    before = db_session.query(SearchHistory).count()

    client.get(
        "/api/v1/search/suggestions", params={"q": "исход"}, headers=headers
    )
    after = db_session.query(SearchHistory).count()
    assert after == before
