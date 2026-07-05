from unittest.mock import MagicMock, patch

from app.services import search_service


def _es_response() -> dict:
    return {
        "hits": {
            "total": {"value": 1},
            "hits": [
                {
                    "_score": 1.0,
                    "_source": {
                        "chunk_id": "doc-1_0",
                        "file_name": "lecture.pdf",
                        "page_number": 1,
                        "text": "кешированный результат",
                        "document_id": "doc-1",
                    },
                }
            ],
        }
    }


def test_identical_query_served_from_cache(db_session, fake_redis):
    es = MagicMock()
    es.search.return_value = _es_response()
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        first = search_service.search(
            db_session, "user-1", "поиск", page=1, limit=10
        )
        second = search_service.search(
            db_session, "user-1", "Поиск", page=1, limit=10
        )

    assert es.search.call_count == 1
    assert first.results[0].chunk_id == second.results[0].chunk_id


def test_cache_invalidation_clears_entries(db_session, fake_redis):
    es = MagicMock()
    es.search.return_value = _es_response()
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ), patch("app.services.search_service.get_redis", return_value=fake_redis):
        search_service.search(db_session, "user-1", "поиск", page=1, limit=10)
        search_service.invalidate_search_cache()
        search_service.search(db_session, "user-1", "поиск", page=1, limit=10)

    assert es.search.call_count == 2
