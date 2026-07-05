"""Elasticsearch client and index management."""

from elasticsearch import Elasticsearch

from app.core.config import settings

_es_client: Elasticsearch | None = None

INDEX_SETTINGS: dict = {
    "settings": {
        "analysis": {
            "filter": {
                "ru_stop": {"type": "stop", "stopwords": "_russian_"},
                "ru_stemmer": {"type": "stemmer", "language": "russian"},
            },
            "analyzer": {
                "analysis-ru": {
                    "type": "custom",
                    "tokenizer": "standard",
                    "filter": ["lowercase", "ru_stop", "ru_stemmer"],
                }
            },
        }
    },
    "mappings": {
        "properties": {
            "document_id": {"type": "keyword"},
            "owner_id": {"type": "keyword"},
            "chunk_id": {"type": "keyword"},
            "file_name": {"type": "keyword"},
            "page_number": {"type": "integer"},
            "text": {"type": "text", "analyzer": "analysis-ru"},
        }
    },
}


def get_es() -> Elasticsearch:
    """Return a lazily-created, process-wide Elasticsearch client.

    :returns: A configured :class:`elasticsearch.Elasticsearch` instance.
    """
    global _es_client
    if _es_client is None:
        _es_client = Elasticsearch(
            settings.elasticsearch_url,
            request_timeout=30,
            retry_on_timeout=True,
            max_retries=3,
        )
    return _es_client


def ensure_index() -> None:
    """Create the ``documents`` index with the Russian analyzer if absent."""
    es = get_es()
    if not es.indices.exists(index=settings.elasticsearch_index):
        es.indices.create(index=settings.elasticsearch_index, body=INDEX_SETTINGS)
