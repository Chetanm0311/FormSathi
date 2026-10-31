"""Document upload and extraction schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):
    document_id: str
    document_type: str
    original_filename: str
    verification_status: str
    uploaded_at: datetime


class ExtractionRequest(BaseModel):
    document_id: UUID


class ExtractionResult(BaseModel):
    document_id: str
    document_type: str
    extracted_fields: dict
    confidence: float
    needs_verification: bool


class DocumentResponse(BaseModel):
    id: UUID
    document_type: str
    original_filename: str
    verification_status: str
    extracted_data: Optional[dict] = None
    extraction_confidence: Optional[float] = None
    uploaded_at: datetime
    download_url: Optional[str] = None  # short-lived signed URL


class ValidationRequest(BaseModel):
    application_id: UUID
    service_code: str


class DocumentChecklistItem(BaseModel):
    requirement_type: str
    document_name: str
    status: str  # AVAILABLE | MISSING | NEEDS_REVIEW
    document_id: Optional[str] = None
    notes: Optional[str] = None


class ValidationResponse(BaseModel):
    application_id: str
    is_complete: bool
    checklist: list[DocumentChecklistItem]
    missing_count: int
    needs_review_count: int
