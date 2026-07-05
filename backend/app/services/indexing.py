"""Indexing of document chunks into Elasticsearch."""

from elasticsearch.helpers import bulk

from app.core.config import settings
from app.core.elasticsearch_client import ensure_index, get_es
from app.services.chunking import TextChunk


def build_chunk_document(
    document_id: str, owner_id: str, file_name: str, chunk: TextChunk
) -> dict:
    """Build a single Elasticsearch document for one text chunk.

    :param document_id: UUID of the parent document.
    :param owner_id: UUID of the user that owns the document.
    :param file_name: Original file name of the parent document.
    :param chunk: The chunk to represent.
    :returns: A dict with the fields stored in the ``documents`` index.
    """
    chunk_id = f"{document_id}_{chunk.index}"
    return {
        "_index": settings.elasticsearch_index,
        "_id": chunk_id,
        "document_id": document_id,
        "owner_id": owner_id,
        "chunk_id": chunk_id,
        "file_name": file_name,
        "page_number": chunk.page_number,
        "text": chunk.text,
    }


def index_chunks(
    document_id: str, owner_id: str, file_name: str, chunks: list[TextChunk]
) -> int:
    """Index all chunks of a document into Elasticsearch.

    :param document_id: UUID of the parent document.
    :param owner_id: UUID of the user that owns the document.
    :param file_name: Original file name of the parent document.
    :param chunks: Chunks to index.
    :returns: The number of successfully indexed chunks.
    """
    ensure_index()
    es = get_es()
    actions = [
        build_chunk_document(document_id, owner_id, file_name, c) for c in chunks
    ]
    if not actions:
        return 0
    success, _ = bulk(es, actions, refresh=True)
    return success


def delete_document_chunks(document_id: str) -> None:
    """Remove all chunks of a document from the index.

    :param document_id: UUID of the document whose chunks should be deleted.
    """
    es = get_es()
    if not es.indices.exists(index=settings.elasticsearch_index):
        return
    es.delete_by_query(
        index=settings.elasticsearch_index,
        body={"query": {"term": {"document_id": document_id}}},
        refresh=True,
        ignore=[404],
    )
