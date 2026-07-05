"""Document upload and listing endpoints."""

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.document import DocumentResponse
from app.services import document_service

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK,
    summary="Загрузить документ",
)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Upload a single PDF or DOCX file and index its contents.

    The file is validated, stored on disk, parsed, chunked and indexed into
    Elasticsearch. The document status reflects the outcome.

    :param file: The uploaded file (multipart/form-data).
    :param db: Database session dependency.
    :param current_user: The authenticated owner of the upload.
    :returns: Metadata for the created document including its final status.
    :raises ValidationError: For unsupported formats or oversize files.
    """
    content = await file.read()
    file_type = document_service.validate_upload(file.filename or "", len(content))

    document_id, file_path = document_service.save_file(content, file_type)
    document = document_service.create_document(
        db,
        current_user.id,
        document_id,
        file.filename or f"{document_id}.{file_type}",
        file_path,
        file_type,
    )
    document = document_service.process_document(db, document)
    return DocumentResponse.model_validate(document)


@router.get(
    "",
    response_model=list[DocumentResponse],
    summary="Список документов",
)
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentResponse]:
    """Return the current user's documents ordered from newest to oldest.

    :param db: Database session dependency.
    :param current_user: The authenticated user.
    :returns: A list of document metadata records owned by the user.
    """
    documents = document_service.list_documents(db, current_user.id)
    return [DocumentResponse.model_validate(doc) for doc in documents]


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить документ",
)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Delete a document, its index chunks, its file and cached results.

    :param document_id: UUID of the document to delete.
    :param db: Database session dependency.
    :param current_user: The authenticated user; only the owner may delete.
    :returns: An empty ``204 No Content`` response.
    :raises NotFoundError: If the document does not exist for this user (404).
    """
    document_service.delete_document(db, current_user.id, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
