"""Text chunking with a fixed size and overlap between neighbours."""

from dataclasses import dataclass

from app.core.config import settings


@dataclass(frozen=True)
class TextChunk:
    """A contiguous slice of document text.

    :param text: The chunk content.
    :param page_number: Source page the chunk originates from.
    :param index: Sequential position of the chunk inside the document.
    """

    text: str
    page_number: int
    index: int


def split_text(
    text: str,
    page_number: int,
    start_index: int = 0,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[TextChunk]:
    """Split a single page of text into overlapping chunks.

    The window advances by ``chunk_size - overlap`` characters so that each
    chunk shares ``overlap`` trailing characters with the next one.

    :param text: Text of one page to split.
    :param page_number: Page number assigned to every produced chunk.
    :param start_index: Index of the first chunk (continues across pages).
    :param chunk_size: Maximum chunk length; defaults to the configured size.
    :param overlap: Overlap between neighbours; defaults to the configured value.
    :returns: A list of :class:`TextChunk` objects, empty when ``text`` is blank.
    """
    size = chunk_size or settings.chunk_size
    step = size - (overlap if overlap is not None else settings.chunk_overlap)
    if step <= 0:
        raise ValueError("chunk_size must be greater than overlap")

    normalized = text.strip()
    if not normalized:
        return []

    chunks: list[TextChunk] = []
    index = start_index
    position = 0
    length = len(normalized)
    while position < length:
        piece = normalized[position : position + size].strip()
        if piece:
            chunks.append(TextChunk(text=piece, page_number=page_number, index=index))
            index += 1
        position += step
    return chunks


def chunk_pages(pages: list[tuple[int, str]]) -> list[TextChunk]:
    """Chunk a list of ``(page_number, text)`` pairs into a flat chunk list.

    :param pages: Ordered pairs of page number and the extracted page text.
    :returns: All chunks across all pages with a continuous index.
    """
    result: list[TextChunk] = []
    for page_number, page_text in pages:
        result.extend(
            split_text(page_text, page_number=page_number, start_index=len(result))
        )
    return result
