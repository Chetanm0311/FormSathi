"""Document upload, OCR extraction, and validation endpoints."""

import os
import uuid
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user
from app.core.config import settings
from app.core.logging import logger
from app.db.session import get_db
from app.models.document import UserDocument
from app.models.user import User
from app.schemas.document import (
    DocumentResponse,
    DocumentUploadResponse,
    ExtractionRequest,
    ExtractionResult,
    ValidationRequest,
    ValidationResponse,
)
from app.services.document_service import DocumentService
from app.storage.factory import get_storage_backend

router = APIRouter(prefix="/documents", tags=["documents"])

_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/jpg", "application/pdf"}


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if file.content_type not in _ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. Accepted: PDF, JPG, PNG",
        )

    storage = get_storage_backend()
    file_bytes = BytesIO(await file.read())
    ref = await storage.upload(file_bytes, file.filename or "upload", file.content_type)

    doc = UserDocument(
        user_id=current_user.id,
        document_type=document_type.upper(),
        original_filename=file.filename or "upload",
        mime_type=file.content_type,
        storage_reference=ref,
        verification_status="PENDING",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    return DocumentUploadResponse(
        document_id=str(doc.id),
        document_type=doc.document_type,
        original_filename=doc.original_filename,
        verification_status=doc.verification_status,
        uploaded_at=doc.uploaded_at,
    )


@router.post("/extract", response_model=ExtractionResult)
async def extract_document(
    req: ExtractionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = await db.scalar(
        select(UserDocument).where(
            UserDocument.id == req.document_id,
            UserDocument.user_id == current_user.id,
            UserDocument.is_deleted == False,  # noqa: E712
        )
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    svc = DocumentService()
    result = await svc.extract(doc)

    doc.extracted_data = result.extracted_fields
    doc.extraction_confidence = result.confidence
    doc.verification_status = "NEEDS_REVIEW" if result.needs_verification else "VERIFIED"
    await db.commit()

    return result


@router.post("/validate", response_model=ValidationResponse)
async def validate_documents(
    req: ValidationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = DocumentService()
    return await svc.validate_for_service(req.application_id, req.service_code, current_user.id, db)


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    docs = await db.scalars(
        select(UserDocument).where(
            UserDocument.user_id == current_user.id,
            UserDocument.is_deleted == False,  # noqa: E712
        )
    )
    storage = get_storage_backend()
    result = []
    for doc in docs:
        url = await storage.get_signed_url(doc.storage_reference, settings.s3_signed_url_expiry_seconds)
        result.append(
            DocumentResponse(
                id=doc.id,
                document_type=doc.document_type,
                original_filename=doc.original_filename,
                verification_status=doc.verification_status,
                extracted_data=doc.extracted_data,
                extraction_confidence=doc.extraction_confidence,
                uploaded_at=doc.uploaded_at,
                download_url=url,
            )
        )
    return result


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = await db.scalar(
        select(UserDocument).where(
            UserDocument.id == document_id,
            UserDocument.user_id == current_user.id,
        )
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    storage = get_storage_backend()
    await storage.delete(doc.storage_reference)
    doc.is_deleted = True
    await db.commit()


@router.get("/download/{filename}")
async def download_local_file(
    filename: str,
    current_user: User = Depends(get_current_user),
):
    """Local-dev only: serve uploaded files. Replaced by S3 presigned URLs in production."""
    path = os.path.join(os.path.abspath(settings.storage_local_path), filename)
    if not os.path.exists(path) or ".." in filename:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)
