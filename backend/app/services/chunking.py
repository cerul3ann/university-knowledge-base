from dataclasses import dataclass

from app.core.config import settings


@dataclass(frozen=True)
class TextChunk:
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
    result: list[TextChunk] = []
    for page_number, page_text in pages:
        result.extend(
            split_text(page_text, page_number=page_number, start_index=len(result))
        )
    return result
