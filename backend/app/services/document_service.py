"""Document upload orchestration: validation, storage, parsing, indexing."""

import os
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import NotFoundError, ValidationError
from app.models.document import Document, DocumentStatus
from app.services.chunking import chunk_pages
from app.services.indexing import (
    delete_document_chunks,
    index_chunks,
)
from app.services.search_service import invalidate_search_cache
from app.services.text_extraction import extract_text


def detect_file_type(file_name: str) -> str:
    """Return the lower-cased extension of a file name without the dot.

    :param file_name: Original file name.
    :returns: The extension, e.g. ``"pdf"`` or ``"docx"``.
    """
    return os.path.splitext(file_name)[1].lower().lstrip(".")


def validate_upload(file_name: str, size: int) -> str:
    """Validate the extension and size of an uploaded file.

    :param file_name: Original file name.
    :param size: File size in bytes.
    :returns: The detected, validated file type.
    :raises ValidationError: If the extension is unsupported or size exceeds
        the configured maximum.
    """
    file_type = detect_file_type(file_name)
    if file_type not in settings.allowed_extensions:
        allowed = ", ".join(settings.allowed_extensions).upper()
        raise ValidationError(
            f"Неподдерживаемый формат файла. Разрешены только: {allowed}"
        )
    if size > settings.max_upload_size:
        max_mb = settings.max_upload_size // (1024 * 1024)
        raise ValidationError(f"Размер файла превышает {max_mb} МБ")
    if size == 0:
        raise ValidationError("Файл пуст")
    return file_type


def save_file(content: bytes, file_type: str) -> tuple[str, str]:
    """Persist file content to the uploads directory under a UUID name.

    :param content: Raw file bytes.
    :param file_type: File extension used for the stored file name.
    :returns: A tuple of ``(document_id, absolute_file_path)``.
    """
    os.makedirs(settings.upload_dir, exist_ok=True)
    document_id = str(uuid.uuid4())
    file_path = os.path.join(settings.upload_dir, f"{document_id}.{file_type}")
    with open(file_path, "wb") as handle:
        handle.write(content)
    return document_id, file_path


def create_document(
    db: Session,
    owner_id: str,
    document_id: str,
    file_name: str,
    file_path: str,
    file_type: str,
) -> Document:
    """Create a document metadata row in the ``uploading`` state.

    :param db: Active database session.
    :param owner_id: UUID of the user that owns the document.
    :param document_id: UUID for the document.
    :param file_name: Original file name.
    :param file_path: Path to the stored file.
    :param file_type: File type (``pdf`` or ``docx``).
    :returns: The persisted :class:`Document`.
    """
    document = Document(
        id=document_id,
        owner_id=owner_id,
        file_name=file_name,
        file_path=file_path,
        file_type=file_type,
        status=DocumentStatus.UPLOADING,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def process_document(db: Session, document: Document) -> Document:
    """Extract text, chunk it, index the chunks and update the status.

    On any failure the document is marked as ``error`` with a message and its
    partial index entries are cleaned up.

    :param db: Active database session.
    :param document: The document row to process.
    :returns: The refreshed :class:`Document` with its final status.
    """
    document.status = DocumentStatus.INDEXING
    db.commit()

    try:
        pages = extract_text(document.file_path, document.file_type)
        chunks = chunk_pages(pages)
        if not chunks:
            raise ValidationError("Документ не содержит извлекаемого текста")
        index_chunks(document.id, document.owner_id, document.file_name, chunks)
        invalidate_search_cache()
        document.status = DocumentStatus.READY
        document.error_message = None
    except ValidationError as exc:
        delete_document_chunks(document.id)
        document.status = DocumentStatus.ERROR
        document.error_message = exc.message
    except Exception:
        delete_document_chunks(document.id)
        document.status = DocumentStatus.ERROR
        document.error_message = "Ошибка индексации документа"
    finally:
        db.commit()
        db.refresh(document)
    return document


def list_documents(db: Session, owner_id: str) -> list[Document]:
    """Return a user's documents ordered from newest to oldest.

    :param db: Active database session.
    :param owner_id: UUID of the user whose documents are requested.
    :returns: A list of :class:`Document` rows owned by the user.
    """
    return (
        db.query(Document)
        .filter(Document.owner_id == owner_id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )


def get_owned_document(db: Session, owner_id: str, document_id: str) -> Document:
    """Return a document that belongs to the user, or raise 404.

    A document owned by another user (or one that does not exist) is reported as
    missing so its existence is never revealed to a different user.

    :param db: Active database session.
    :param owner_id: UUID of the user requesting the document.
    :param document_id: UUID of the document to look up.
    :returns: The owned :class:`Document`.
    :raises NotFoundError: If no such document exists for this user.
    """
    document = (
        db.query(Document)
        .filter(Document.id == document_id, Document.owner_id == owner_id)
        .first()
    )
    if document is None:
        raise NotFoundError("Документ не найден")
    return document


def _remove_stored_file(file_path: str) -> None:
    """Delete a stored file only if it resides inside the uploads directory.

    Guards against path traversal: a file outside :data:`settings.upload_dir`
    is never touched.

    :param file_path: Path of the file to delete.
    """
    upload_root = os.path.realpath(settings.upload_dir)
    target = os.path.realpath(file_path)
    try:
        if os.path.commonpath([upload_root, target]) != upload_root:
            return
    except ValueError:
        return
    if os.path.isfile(target):
        os.remove(target)


def delete_document(db: Session, owner_id: str, document_id: str) -> None:
    """Delete a document, its index chunks, its file and cached search results.

    Only the owner may delete a document. A document that belongs to another
    user is reported as missing so its existence is never revealed.

    :param db: Active database session.
    :param owner_id: UUID of the user requesting the deletion.
    :param document_id: UUID of the document to delete.
    :raises NotFoundError: If no such document exists for this user.
    """
    document = (
        db.query(Document)
        .filter(Document.id == document_id, Document.owner_id == owner_id)
        .first()
    )
    if document is None:
        raise NotFoundError("Документ не найден")

    delete_document_chunks(document_id)
    _remove_stored_file(document.file_path)
    db.delete(document)
    db.commit()
    invalidate_search_cache()
