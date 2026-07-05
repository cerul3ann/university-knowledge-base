"""Generate the binary test fixtures used by the backend test suite.

The script depends only on the Python standard library so it can be run in any
environment without installing extra packages. It produces a small but valid
PDF and DOCX, an empty (text-less) document of each type, a corrupted PDF, an
unsupported file type and a DOCX whose text uses a non-standard font.

Run from the repository root::

    python backend/tests/fixtures/generate_fixtures.py
"""

import os
import zipfile

FIXTURES_DIR = os.path.dirname(os.path.abspath(__file__))

# A font that is not part of the default document theme; used to prove that
# text extraction ignores font metadata (fixture nonstandard_font.docx).
NON_STANDARD_FONT = "Old English Text MT"

# Fixed timestamp so regenerated archives are byte-for-byte reproducible.
_ZIP_DATE = (2020, 1, 1, 0, 0, 0)


def _build_pdf(lines: list[str]) -> bytes:
    """Build a minimal single-page PDF containing the given text lines.

    :param lines: Lines of ASCII text to render on the page.
    :returns: The complete PDF file as bytes.
    """
    content_lines = ["BT", "/F1 14 Tf", "72 760 Td", "16 TL"]
    for line in lines:
        escaped = line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        content_lines.append(f"({escaped}) Tj")
        content_lines.append("T*")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1")

    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objects.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
    )
    objects.append(
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
    )
    objects.append(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    )

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"

    xref_offset = len(pdf)
    count = len(objects) + 1
    pdf += f"xref\n0 {count}\n".encode()
    pdf += b"0000000000 65535 f \n"
    for offset in offsets:
        pdf += f"{offset:010d} 00000 n \n".encode()
    pdf += (
        b"trailer\n<< /Size " + str(count).encode() + b" /Root 1 0 R >>\n"
        b"startxref\n" + str(xref_offset).encode() + b"\n%%EOF"
    )
    return bytes(pdf)


def _build_docx(paragraphs: list[str], font: str | None = None) -> bytes:
    """Build a minimal valid DOCX package containing the given paragraphs.

    :param paragraphs: Paragraph texts to include in the document body.
    :param font: Optional font applied to every run via ``w:rFonts``.
    :returns: The DOCX file as bytes.
    """
    run_props = (
        f'<w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/></w:rPr>'
        if font
        else ""
    )
    body = "".join(
        f'<w:p><w:r>{run_props}<w:t xml:space="preserve">{text}</w:t></w:r></w:p>'
        for text in paragraphs
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )

    import io

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in (
            ("[Content_Types].xml", content_types),
            ("_rels/.rels", root_rels),
            ("word/document.xml", document_xml),
        ):
            info = zipfile.ZipInfo(name, date_time=_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


def _build_docx_pages(pages: list[str]) -> bytes:
    """Build a DOCX whose pages are separated by *explicit* page breaks.

    Each entry of ``pages`` becomes one paragraph; between consecutive pages a
    run carrying ``<w:br w:type="page"/>`` is inserted. This mirrors what an
    author does with "Insert → Page Break" and lets the DOCX reader recover a
    logical page number per fragment.

    :param pages: Text of each logical page, in order.
    :returns: The DOCX file as bytes.
    """
    parts: list[str] = []
    for position, text in enumerate(pages):
        if position > 0:
            parts.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        parts.append(
            f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'
        )
    body = "".join(parts)
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )

    import io

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in (
            ("[Content_Types].xml", content_types),
            ("_rels/.rels", root_rels),
            ("word/document.xml", document_xml),
        ):
            info = zipfile.ZipInfo(name, date_time=_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


def _write(name: str, data: bytes) -> None:
    """Write fixture bytes to ``name`` inside the fixtures directory.

    :param name: File name relative to the fixtures directory.
    :param data: File content.
    """
    path = os.path.join(FIXTURES_DIR, name)
    with open(path, "wb") as handle:
        handle.write(data)
    print(f"wrote {name} ({len(data)} bytes)")


def main() -> None:
    """Generate and write every fixture file."""
    _write(
        "sample.pdf",
        _build_pdf(
            [
                "University knowledge base sample document.",
                "Elasticsearch enables full text search over chunks.",
                "This page contains searchable indexed content.",
            ]
        ),
    )
    _write("empty.pdf", _build_pdf([]))
    _write(
        "sample.docx",
        _build_docx(
            [
                "University knowledge base sample document.",
                "Full text search retrieves relevant fragments.",
                "Redis caches repeated search queries.",
            ]
        ),
    )
    _write("empty.docx", _build_docx([]))
    _write(
        "nonstandard_font.docx",
        _build_docx(
            [
                "Document rendered with a non-standard font face.",
                "Text extraction must ignore font metadata entirely.",
            ],
            font=NON_STANDARD_FONT,
        ),
    )
    _write(
        "docx_page_breaks.docx",
        _build_docx_pages(
            [
                "PAGEONE Introduction chapter about knowledge base indexing.",
                "PAGETWO Elasticsearch ranking and relevance scoring details.",
                "PAGETHREE Redis caching layer and search history overview.",
            ]
        ),
    )
    _write("corrupted.pdf", b"%PDF-1.4 this file is intentionally broken \x00\x01")
    _write("unsupported.txt", b"Plain text file with an unsupported extension.\n")


if __name__ == "__main__":
    main()
