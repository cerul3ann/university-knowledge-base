"""Pydantic schemas for document upload and listing responses."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentStatus


class DocumentResponse(BaseModel):
    """Response returned after upload and used in document listings."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    file_name: str
    uploaded_at: datetime
    status: DocumentStatus
    error_message: str | None = None
