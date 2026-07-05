"""Tests for building and indexing Elasticsearch documents."""

from unittest.mock import patch

from app.core.config import settings
from app.services.chunking import TextChunk
from app.services.indexing import build_chunk_document, index_chunks


def test_build_chunk_document_fields():
    """A built ES document carries all required metadata fields."""
    chunk = TextChunk(text="пример текста", page_number=3, index=7)
    doc = build_chunk_document("doc-123", "owner-1", "lecture.pdf", chunk)
    assert doc["_index"] == settings.elasticsearch_index
    assert doc["document_id"] == "doc-123"
    assert doc["owner_id"] == "owner-1"
    assert doc["chunk_id"] == "doc-123_7"
    assert doc["file_name"] == "lecture.pdf"
    assert doc["page_number"] == 3
    assert doc["text"] == "пример текста"


def test_index_chunks_uses_bulk():
    """Indexing delegates to the Elasticsearch bulk helper once."""
    chunks = [
        TextChunk(text="a", page_number=1, index=0),
        TextChunk(text="b", page_number=1, index=1),
    ]
    with patch("app.services.indexing.ensure_index"), patch(
        "app.services.indexing.get_es"
    ), patch("app.services.indexing.bulk", return_value=(2, [])) as mock_bulk:
        indexed = index_chunks("doc-1", "owner-1", "file.pdf", chunks)
    assert indexed == 2
    assert mock_bulk.call_count == 1


def test_index_chunks_empty_list():
    """Indexing an empty chunk list indexes nothing."""
    with patch("app.services.indexing.ensure_index"), patch(
        "app.services.indexing.get_es"
    ):
        assert index_chunks("doc-1", "owner-1", "file.pdf", []) == 0
