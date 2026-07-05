"""Tests for upload validation rules."""

import pytest

from app.core.config import settings
from app.core.errors import ValidationError
from app.services.document_service import detect_file_type, validate_upload


def test_accepts_pdf():
    """A PDF within the size limit is accepted and typed as ``pdf``."""
    assert validate_upload("lecture.pdf", 1024) == "pdf"


def test_accepts_docx():
    """A DOCX within the size limit is accepted and typed as ``docx``."""
    assert validate_upload("notes.DOCX", 2048) == "docx"


def test_rejects_unsupported_format():
    """An unsupported extension raises a validation error."""
    with pytest.raises(ValidationError):
        validate_upload("archive.zip", 1024)


def test_rejects_oversize_file():
    """A file larger than the configured maximum is rejected."""
    with pytest.raises(ValidationError):
        validate_upload("big.pdf", settings.max_upload_size + 1)


def test_rejects_empty_file():
    """A zero-byte file is rejected."""
    with pytest.raises(ValidationError):
        validate_upload("empty.pdf", 0)


def test_detect_file_type():
    """Extension detection is case-insensitive and strips the dot."""
    assert detect_file_type("Report.PDF") == "pdf"
    assert detect_file_type("a.b.docx") == "docx"
