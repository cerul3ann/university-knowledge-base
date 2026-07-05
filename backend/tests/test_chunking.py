"""Tests for the text chunking logic (1000 chars, 100 overlap)."""

from app.services.chunking import chunk_pages, split_text


def test_chunk_size_and_overlap():
    """Chunks respect the 1000/100 window with a 900-character stride."""
    text = "a" * 2500
    chunks = split_text(text, page_number=1, chunk_size=1000, overlap=100)
    assert [len(c.text) for c in chunks] == [1000, 1000, 700]
    assert all(c.page_number == 1 for c in chunks)


def test_overlap_content_matches():
    """Neighbouring chunks share exactly ``overlap`` characters."""
    text = "".join(str(i % 10) for i in range(2000))
    chunks = split_text(text, page_number=1, chunk_size=1000, overlap=100)
    first_tail = chunks[0].text[-100:]
    second_head = chunks[1].text[:100]
    assert first_tail == second_head


def test_indices_are_sequential():
    """Chunk indices increase from the provided start index."""
    chunks = split_text("x" * 3000, page_number=2, start_index=5)
    assert [c.index for c in chunks] == [5, 6, 7, 8]


def test_blank_text_yields_no_chunks():
    """Whitespace-only text produces no chunks."""
    assert split_text("   \n  ", page_number=1) == []


def test_chunk_pages_preserves_page_numbers():
    """Chunking across pages keeps page numbers and a continuous index."""
    pages = [(1, "alpha " * 300), (2, "beta " * 300)]
    chunks = chunk_pages(pages)
    page_one = [c for c in chunks if c.page_number == 1]
    page_two = [c for c in chunks if c.page_number == 2]
    assert page_one and page_two
    assert [c.index for c in chunks] == list(range(len(chunks)))
