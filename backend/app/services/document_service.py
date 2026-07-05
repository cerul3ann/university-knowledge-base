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
    return os.path.splitext(file_name)[1].lower().lstrip(".")


def validate_upload(file_name: str, size: int) -> str:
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
    return (
        db.query(Document)
        .filter(Document.owner_id == owner_id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )


def get_owned_document(db: Session, owner_id: str, document_id: str) -> Document:
    document = (
        db.query(Document)
        .filter(Document.id == document_id, Document.owner_id == owner_id)
        .first()
    )
    if document is None:
        raise NotFoundError("Документ не найден")
    return document


def _remove_stored_file(file_path: str) -> None:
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
