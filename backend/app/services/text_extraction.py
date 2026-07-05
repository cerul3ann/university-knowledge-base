"""Text extraction from PDF and DOCX documents."""

from collections.abc import Iterator

import pdfplumber
from docx import Document as DocxDocument
from docx.oxml.ns import qn

from app.core.errors import ValidationError

# Fully-qualified OOXML tags used while walking a paragraph in document order.
_W_T = qn("w:t")
_W_TAB = qn("w:tab")
_W_CR = qn("w:cr")
_W_BR = qn("w:br")
_W_TYPE = qn("w:type")
_W_LAST_RENDERED = qn("w:lastRenderedPageBreak")
_W_PPR = qn("w:pPr")
_W_PAGE_BREAK_BEFORE = qn("w:pageBreakBefore")


def extract_pdf(file_path: str) -> list[tuple[int, str]]:
    """Extract text from a PDF, preserving the source page number.

    :param file_path: Absolute path to the PDF file.
    :returns: A list of ``(page_number, text)`` pairs (1-based page numbers).
    :raises ValidationError: If the file cannot be opened or parsed as PDF.
    """
    pages: list[tuple[int, str]] = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for number, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append((number, text))
    except Exception as exc:  # pdfplumber raises a variety of low-level errors
        raise ValidationError("Не удалось прочитать PDF-файл") from exc
    return pages


def _iter_paragraph_segments(paragraph_xml) -> Iterator[str]:
    """Yield a paragraph's text, split on explicit page breaks.

    The paragraph is walked in document order. Text nodes are accumulated into a
    buffer; an explicit page break (``<w:br w:type="page"/>``) or Word's
    ``<w:lastRenderedPageBreak/>`` hint flushes the buffer as a segment, so the
    caller can start a new logical page. A single yield with the whole text means
    the paragraph contains no page break.

    :param paragraph_xml: The ``<w:p>`` lxml element of a paragraph.
    :returns: An iterator of text segments separated by page breaks.
    """
    buffer: list[str] = []
    for node in paragraph_xml.iter():
        tag = node.tag
        if tag == _W_T:
            buffer.append(node.text or "")
        elif tag == _W_TAB:
            buffer.append("\t")
        elif tag == _W_CR:
            buffer.append("\n")
        elif tag == _W_LAST_RENDERED:
            yield "".join(buffer)
            buffer = []
        elif tag == _W_BR and node.get(_W_TYPE) == "page":
            yield "".join(buffer)
            buffer = []
    yield "".join(buffer)


def extract_docx(file_path: str) -> list[tuple[int, str]]:
    """Extract text from a DOCX file, assigning a *logical* page number.

    ``python-docx`` does not expose physical page boundaries (those depend on the
    editor, fonts and print settings), so real pagination cannot be recovered.
    Instead, this reader honours explicit layout breaks that the author put in the
    file — ``<w:br w:type="page"/>``, a paragraph's ``<w:pageBreakBefore/>`` and
    Word's ``<w:lastRenderedPageBreak/>`` hint — and increments a logical page
    counter at each one. Text before the first break is page ``1`` and every
    following fragment gets the next number. A document without any explicit
    break therefore stays on page ``1``, matching the previous behaviour.

    :param file_path: Absolute path to the DOCX file.
    :returns: A list of ``(page_number, text)`` pairs with sequential logical
        page numbers, or an empty list when there is no extractable text.
    :raises ValidationError: If the file cannot be opened or parsed as DOCX.
    """
    try:
        document = DocxDocument(file_path)
    except Exception as exc:
        raise ValidationError("Не удалось прочитать DOCX-файл") from exc

    # Text is collected per logical page; a new bucket starts at every break.
    pages: list[list[str]] = [[]]

    for paragraph in document.paragraphs:
        p = paragraph._p
        properties = p.find(_W_PPR)
        # "Page break before" only starts a new page when the current one is not
        # already empty, so a leading break never produces a blank first page.
        if (
            properties is not None
            and properties.find(_W_PAGE_BREAK_BEFORE) is not None
            and pages[-1]
        ):
            pages.append([])

        for position, segment in enumerate(_iter_paragraph_segments(p)):
            if position > 0:
                # A break was encountered inside the paragraph: open a new page.
                pages.append([])
            cleaned = segment.strip()
            if cleaned:
                pages[-1].append(cleaned)

    # Emit non-empty pages, numbering them sequentially so empty buckets left by
    # consecutive breaks never create gaps in the reported page numbers.
    result: list[tuple[int, str]] = []
    page_number = 1
    for texts in pages:
        joined = "\n".join(texts)
        if joined.strip():
            result.append((page_number, joined))
            page_number += 1
    return result


def extract_text(file_path: str, file_type: str) -> list[tuple[int, str]]:
    """Dispatch extraction based on the document type.

    :param file_path: Absolute path to the file on disk.
    :param file_type: Either ``"pdf"`` or ``"docx"``.
    :returns: A list of ``(page_number, text)`` pairs.
    :raises ValidationError: For unsupported types or unreadable files.
    """
    if file_type == "pdf":
        return extract_pdf(file_path)
    if file_type == "docx":
        return extract_docx(file_path)
    raise ValidationError(f"Неподдерживаемый тип файла: {file_type}")
