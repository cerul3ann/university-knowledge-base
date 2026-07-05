"""Tests for the document upload flow and listing endpoint."""

import os
from unittest.mock import patch

from app.models.document import DocumentStatus
from tests.conftest import fixture_path


def _upload(client, fixture_name: str, content_type: str, headers: dict):
    """Upload a fixture file through the API as an authenticated user.

    :param client: Test client.
    :param fixture_name: Name of the fixture file to send.
    :param content_type: MIME type to attach to the multipart part.
    :param headers: Authorization headers for the request.
    :returns: The HTTP response.
    """
    with open(fixture_path(fixture_name), "rb") as handle:
        return client.post(
            "/api/v1/documents/upload",
            files={"file": (fixture_name, handle, content_type)},
            headers=headers,
        )


def test_upload_pdf_becomes_ready(client, auth_headers):
    """Uploading a valid PDF parses, indexes and reaches the ready state."""
    with patch("app.services.document_service.index_chunks", return_value=3), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        response = _upload(client, "sample.pdf", "application/pdf", auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == DocumentStatus.READY.value
    assert body["file_name"] == "sample.pdf"
    assert body["error_message"] is None


def test_upload_docx_becomes_ready(client, auth_headers):
    """Uploading a valid DOCX reaches the ready state."""
    with patch("app.services.document_service.index_chunks", return_value=2), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        response = _upload(
            client,
            "sample.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            auth_headers,
        )
    assert response.status_code == 200
    assert response.json()["status"] == DocumentStatus.READY.value


def test_upload_unsupported_format_rejected(client, auth_headers):
    """Uploading an unsupported file type returns HTTP 400."""
    response = _upload(client, "unsupported.txt", "text/plain", auth_headers)
    assert response.status_code == 400
    assert "error" in response.json()


def test_upload_empty_pdf_marked_error(client, auth_headers):
    """A text-less PDF is stored but flagged as an error document."""
    with patch("app.services.document_service.index_chunks", return_value=0), patch(
        "app.services.document_service.invalidate_search_cache"
    ), patch("app.services.document_service.delete_document_chunks"):
        response = _upload(client, "empty.pdf", "application/pdf", auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == DocumentStatus.ERROR.value


def test_list_documents_newest_first(client, auth_headers):
    """The document list is returned ordered from newest to oldest."""
    with patch("app.services.document_service.index_chunks", return_value=1), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        _upload(client, "sample.pdf", "application/pdf", auth_headers)
        _upload(client, "sample.docx", "application/octet-stream", auth_headers)

    listing = client.get("/api/v1/documents", headers=auth_headers)
    assert listing.status_code == 200
    names = [doc["file_name"] for doc in listing.json()]
    assert names[0] == "sample.docx"
    assert "sample.pdf" in names


def test_delete_document_removes_record(client, auth_headers):
    """Deleting a document returns 204 and drops it from the listing."""
    with patch("app.services.document_service.index_chunks", return_value=3), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        upload = _upload(client, "sample.pdf", "application/pdf", auth_headers)
    document_id = upload.json()["id"]

    with patch(
        "app.services.document_service.delete_document_chunks"
    ) as delete_chunks, patch(
        "app.services.document_service.invalidate_search_cache"
    ) as invalidate:
        response = client.delete(
            f"/api/v1/documents/{document_id}", headers=auth_headers
        )

    assert response.status_code == 204
    assert response.content == b""
    delete_chunks.assert_called_once_with(document_id)
    invalidate.assert_called_once()
    assert client.get("/api/v1/documents", headers=auth_headers).json() == []


def test_delete_missing_document_returns_404(client, auth_headers):
    """Deleting an unknown id returns the unified 404 error shape."""
    with patch("app.services.document_service.delete_document_chunks"), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        response = client.delete(
            "/api/v1/documents/does-not-exist", headers=auth_headers
        )
    assert response.status_code == 404
    assert "error" in response.json()


def test_delete_document_removes_stored_file(client, auth_headers):
    """Deleting a document removes its file from the uploads directory."""
    from app.core.config import settings

    with patch("app.services.document_service.index_chunks", return_value=1), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        upload = _upload(client, "sample.pdf", "application/pdf", auth_headers)
    document_id = upload.json()["id"]
    stored_path = os.path.join(settings.upload_dir, f"{document_id}.pdf")
    assert os.path.isfile(stored_path)

    with patch("app.services.document_service.delete_document_chunks"), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        client.delete(f"/api/v1/documents/{document_id}", headers=auth_headers)

    assert not os.path.exists(stored_path)


def test_remove_stored_file_ignores_paths_outside_uploads(tmp_path):
    """A file outside UPLOAD_DIR is never deleted (path-traversal guard)."""
    from app.services import document_service

    outside = tmp_path / "keep_me.pdf"
    outside.write_bytes(b"important")
    document_service._remove_stored_file(str(outside))
    assert outside.exists()
