"""Tests for PDF and DOCX text extraction."""

import pytest

from app.core.errors import ValidationError
from app.services.chunking import chunk_pages
from app.services.text_extraction import extract_docx, extract_pdf, extract_text
from tests.conftest import fixture_path


def test_extract_pdf_returns_pages_with_text():
    """A valid PDF yields at least one page with non-empty text."""
    pages = extract_pdf(fixture_path("sample.pdf"))
    assert pages
    assert pages[0][0] == 1
    assert "search" in " ".join(text for _, text in pages).lower()


def test_extract_empty_pdf_returns_no_pages():
    """A text-less PDF yields no pages."""
    assert extract_pdf(fixture_path("empty.pdf")) == []


def test_extract_corrupted_pdf_raises():
    """A corrupted PDF raises a validation error rather than crashing."""
    with pytest.raises(ValidationError):
        extract_pdf(fixture_path("corrupted.pdf"))


def test_extract_docx_returns_text_on_page_one():
    """A valid DOCX yields its text reported on page 1."""
    pages = extract_docx(fixture_path("sample.docx"))
    assert pages
    assert pages[0][0] == 1
    assert "search" in pages[0][1].lower()


def test_extract_empty_docx_returns_no_pages():
    """A DOCX without text paragraphs yields no pages."""
    assert extract_docx(fixture_path("empty.docx")) == []


def test_extract_docx_with_nonstandard_font_returns_text():
    """Text is extracted from a DOCX regardless of its (non-standard) font."""
    pages = extract_docx(fixture_path("nonstandard_font.docx"))
    assert pages
    assert pages[0][0] == 1
    assert "non-standard font" in pages[0][1].lower()


def test_extract_docx_with_page_breaks_yields_logical_pages():
    """Explicit page breaks split a DOCX into sequential logical pages."""
    pages = extract_docx(fixture_path("docx_page_breaks.docx"))
    assert [number for number, _ in pages] == [1, 2, 3]
    assert "PAGEONE" in pages[0][1]


def test_extract_docx_page_number_advances_after_break():
    """Text after a page break carries the next logical page number."""
    pages = extract_docx(fixture_path("docx_page_breaks.docx"))
    by_number = {number: text for number, text in pages}
    assert "PAGETWO" in by_number[2]
    assert "PAGETHREE" in by_number[3]
    # Markers must not bleed across logical pages.
    assert "PAGETWO" not in by_number[1]
    assert "PAGEONE" not in by_number[2]


def test_chunks_do_not_cross_logical_page_boundaries():
    """Chunking keeps every chunk within a single logical DOCX page."""
    pages = extract_docx(fixture_path("docx_page_breaks.docx"))
    markers = {1: "PAGEONE", 2: "PAGETWO", 3: "PAGETHREE"}
    for chunk in chunk_pages(pages):
        own_marker = markers[chunk.page_number]
        others = [m for n, m in markers.items() if n != chunk.page_number]
        assert own_marker in chunk.text
        assert all(other not in chunk.text for other in others)


def test_plain_docx_without_breaks_stays_on_page_one():
    """A DOCX with no explicit break keeps all its text on page 1."""
    pages = extract_docx(fixture_path("sample.docx"))
    assert [number for number, _ in pages] == [1]


def test_extract_text_dispatch_unsupported_type():
    """Dispatching an unsupported type raises a validation error."""
    with pytest.raises(ValidationError):
        extract_text(fixture_path("unsupported.txt"), "txt")
