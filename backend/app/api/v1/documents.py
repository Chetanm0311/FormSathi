"""Document upload, OCR extraction, and validation endpoints."""

import os
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.application import Application, ApplicationDocument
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


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = await DocumentService().save_upload(file, document_type, current_user, db)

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

    # A document that backs a submitted application is the admin's evidence: keep it until
    # the application has been rejected.
    in_use = await db.scalar(
        select(Application.application_status)
        .join(ApplicationDocument, ApplicationDocument.application_id == Application.id)
        .where(
            ApplicationDocument.document_id == doc.id,
            Application.application_status != "REJECTED",
        )
        .limit(1)
    )
    if in_use:
        raise HTTPException(
            status_code=409,
            detail="This document is part of a submitted application and can't be deleted.",
        )

    storage = get_storage_backend()
    await storage.delete(doc.storage_reference)
    doc.is_deleted = True
    await db.commit()


@router.get("/download/{filename}")
async def download_local_file(
    filename: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Serve a stored file for the local and Vercel Blob backends (S3 uses presigned URLs).

    Only the document's owner or an admin may fetch it."""
    if os.path.basename(filename) != filename:  # no path tricks
        raise HTTPException(status_code=404, detail="File not found")

    doc = await db.scalar(
        select(UserDocument).where(
            UserDocument.storage_reference.in_(
                [f"local://{filename}", f"blob://documents/{filename}"]
            ),
            UserDocument.is_deleted == False,  # noqa: E712
        )
    )
    # Same 404 whether the file doesn't exist or isn't yours.
    if doc is None or (doc.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=404, detail="File not found")

    if doc.storage_reference.startswith("blob://"):
        try:
            data = await get_storage_backend().read(doc.storage_reference)  # type: ignore[attr-defined]
        except FileNotFoundError:  # BlobNotFoundError subclasses it
            raise HTTPException(status_code=404, detail="File not found")
        safe_name = doc.original_filename.replace('"', "")
        return Response(
            content=data,
            media_type=doc.mime_type or "application/octet-stream",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, no-store",
            },
        )

    path = os.path.join(os.path.abspath(settings.storage_local_path), filename)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, filename=doc.original_filename)
