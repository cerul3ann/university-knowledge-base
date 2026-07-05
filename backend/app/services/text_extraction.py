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
    pages: list[tuple[int, str]] = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for number, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append((number, text))
    except Exception as exc:
        raise ValidationError("Не удалось прочитать PDF-файл") from exc
    return pages


def _iter_paragraph_segments(paragraph_xml) -> Iterator[str]:
    """Yield a paragraph's text, split on explicit page breaks."""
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
    """Extract text from a DOCX file, assigning a *logical* page number."""
    try:
        document = DocxDocument(file_path)
    except Exception as exc:
        raise ValidationError("Не удалось прочитать DOCX-файл") from exc

    pages: list[list[str]] = [[]]

    for paragraph in document.paragraphs:
        p = paragraph._p
        properties = p.find(_W_PPR)
        # "Page break before" only starts a new page when the current one is not empty.
        if (
            properties is not None
            and properties.find(_W_PAGE_BREAK_BEFORE) is not None
            and pages[-1]
        ):
            pages.append([])

        for position, segment in enumerate(_iter_paragraph_segments(p)):
            if position > 0:
                pages.append([])
            cleaned = segment.strip()
            if cleaned:
                pages[-1].append(cleaned)

    # Number only non-empty pages so consecutive breaks leave no gaps.
    result: list[tuple[int, str]] = []
    page_number = 1
    for texts in pages:
        joined = "\n".join(texts)
        if joined.strip():
            result.append((page_number, joined))
            page_number += 1
    return result


def extract_text(file_path: str, file_type: str) -> list[tuple[int, str]]:
    if file_type == "pdf":
        return extract_pdf(file_path)
    if file_type == "docx":
        return extract_docx(file_path)
    raise ValidationError(f"Неподдерживаемый тип файла: {file_type}")
