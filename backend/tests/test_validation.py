import pytest

from app.core.config import settings
from app.core.errors import ValidationError
from app.services.document_service import detect_file_type, validate_upload


def test_accepts_pdf():
    assert validate_upload("lecture.pdf", 1024) == "pdf"


def test_accepts_docx():
    assert validate_upload("notes.DOCX", 2048) == "docx"


def test_rejects_unsupported_format():
    with pytest.raises(ValidationError):
        validate_upload("archive.zip", 1024)


def test_rejects_oversize_file():
    with pytest.raises(ValidationError):
        validate_upload("big.pdf", settings.max_upload_size + 1)


def test_rejects_empty_file():
    with pytest.raises(ValidationError):
        validate_upload("empty.pdf", 0)


def test_detect_file_type():
    assert detect_file_type("Report.PDF") == "pdf"
    assert detect_file_type("a.b.docx") == "docx"
