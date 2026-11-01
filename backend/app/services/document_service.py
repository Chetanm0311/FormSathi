"""Document processing service — upload, OCR extraction and validation."""

import asyncio
import os
import re
import threading
import uuid
from io import BytesIO
from typing import Any

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.document import UserDocument
from app.models.user import User
from app.schemas.document import (
    DocumentChecklistItem,
    ExtractionResult,
    ValidationResponse,
)
from app.storage.factory import get_storage_backend

ALLOWED_UPLOAD_TYPES = {"image/jpeg", "image/jpg", "image/png", "application/pdf"}

# The first bytes of each accepted format. Browsers send the content-type header
# themselves, so we also check the file really starts like the format it claims to be.
_MAGIC_PREFIXES = {
    "application/pdf": (b"%PDF",),
    "image/png": (b"\x89PNG",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/jpg": (b"\xff\xd8\xff",),
}

# PaddleOCR loads large models; build it once and reuse it. It is also not safe to
# call from several threads at once, hence the lock.
_OCR_ENGINE: Any = None
_OCR_LOCK = threading.Lock()


def _safe_filename(name: str | None) -> str:
    """Strip any path components / odd characters from a client-supplied filename."""
    base = os.path.basename((name or "upload").replace("\\", "/")) or "upload"
    base = re.sub(r"[^\w.\- ]", "_", base).strip() or "upload"
    return base[:100]


class DocumentService:
    """Handles uploads, OCR extraction and document checklist validation."""

    # ── Upload ────────────────────────────────────────────────────────────

    async def save_upload(
        self,
        file: UploadFile,
        document_type: str,
        user: User,
        db: AsyncSession,
    ) -> UserDocument:
        """Validate an uploaded file, store its bytes and create the UserDocument row.

        Raises HTTPException for unsupported / empty / oversized / mislabelled files.
        """
        content_type = (file.content_type or "").lower()
        if content_type not in ALLOWED_UPLOAD_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {file.content_type}. Accepted: PDF, JPG, PNG",
            )

        max_bytes = settings.max_upload_mb * 1024 * 1024
        data = await file.read(max_bytes + 1)  # never buffer more than the limit + 1 byte
        if not data:
            raise HTTPException(status_code=400, detail="The uploaded file is empty")
        if len(data) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size is {settings.max_upload_mb} MB",
            )
        if not data.startswith(_MAGIC_PREFIXES[content_type]):
            raise HTTPException(
                status_code=400,
                detail="The file contents do not match its type. Please upload a real PDF, JPG or PNG.",
            )

        filename = _safe_filename(file.filename)
        storage = get_storage_backend()
        ref = await storage.upload(BytesIO(data), filename, content_type)

        doc = UserDocument(
            user_id=user.id,
            document_type=document_type.strip().upper(),
            original_filename=filename,
            mime_type=content_type,
            storage_reference=ref,
            verification_status="PENDING",
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)
        return doc

    # ── OCR ───────────────────────────────────────────────────────────────

    async def extract(self, doc: UserDocument) -> ExtractionResult:
        """Run OCR on a stored document and return structured fields."""
        extracted: dict[str, Any] = {}
        confidence = 0.0
        needs_verification = True

        local_path = self._resolve_local_path(doc.storage_reference)
        if local_path and os.path.exists(local_path):
            try:
                # OCR is CPU-bound and synchronous — keep it off the event loop so other
                # requests (and the chat) stay responsive while a document is processed.
                result = await asyncio.to_thread(self._run_ocr, local_path)
                extracted = self._parse_ocr_result(result)
                confidence = self._estimate_confidence(result)
                needs_verification = confidence < 0.85
            except ImportError:
                logger.warning("PaddleOCR not installed; returning empty extraction")
            except Exception as exc:
                logger.error("OCR extraction failed: %s", exc)
        else:
            logger.warning("OCR: local file not found, skipping: %s", doc.storage_reference)

        return ExtractionResult(
            document_id=str(doc.id),
            document_type=doc.document_type,
            extracted_fields=extracted,
            confidence=confidence,
            needs_verification=needs_verification,
        )

    def _run_ocr(self, local_path: str) -> Any:
        global _OCR_ENGINE
        with _OCR_LOCK:
            if _OCR_ENGINE is None:
                from paddleocr import PaddleOCR

                _OCR_ENGINE = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            return _OCR_ENGINE.ocr(local_path, cls=True)

    def _resolve_local_path(self, storage_reference: str) -> str | None:
        if storage_reference.startswith("local://"):
            filename = storage_reference.removeprefix("local://")
            return os.path.join(os.path.abspath(settings.storage_local_path), filename)
        return None

    def _parse_ocr_result(self, ocr_result: Any) -> dict:
        """Convert raw PaddleOCR output to a flat dict of text blocks."""
        lines = []
        if ocr_result:
            for page in ocr_result:
                if page:
                    for line in page:
                        if line and len(line) >= 2:
                            text = line[1][0] if isinstance(line[1], (list, tuple)) else str(line[1])
                            lines.append(text)
        return {"raw_text_lines": lines, "full_text": " ".join(lines)}

    def _estimate_confidence(self, ocr_result: Any) -> float:
        scores = []
        if ocr_result:
            for page in ocr_result:
                if page:
                    for line in page:
                        if line and len(line) >= 2 and isinstance(line[1], (list, tuple)):
                            scores.append(float(line[1][1]))
        return sum(scores) / len(scores) if scores else 0.0

    # ── Checklist validation ──────────────────────────────────────────────

    async def validate_for_service(
        self,
        application_id: uuid.UUID,
        service_code: str,
        user_id: uuid.UUID,
        db: AsyncSession,
    ) -> ValidationResponse:
        """Validate uploaded documents against service requirements."""
        import json

        rules_dir = os.path.join(
            os.path.dirname(__file__), "..", "knowledge_base", "rules"
        )
        fname = f"{service_code.lower().replace('_cert', '')}_rules.json"
        rules_path = os.path.join(rules_dir, fname)
        if not os.path.exists(rules_path):
            raise HTTPException(status_code=404, detail=f"Rules not found for {service_code}")

        with open(rules_path) as f:
            rules = json.load(f)

        # Get user's uploaded documents
        docs = await db.scalars(
            select(UserDocument).where(
                UserDocument.user_id == user_id,
                UserDocument.is_deleted == False,  # noqa: E712
            )
        )
        uploaded_types = {d.document_type.upper() for d in docs}

        checklist = []
        required_groups = rules.get("required_documents", {})

        for group_key, group_data in required_groups.items():
            options = [o.upper() for o in group_data.get("options", [])]
            is_mandatory_all = group_data.get("group") == "ALL_MANDATORY"

            if is_mandatory_all:
                for opt in options:
                    found = opt in uploaded_types or any(opt in t for t in uploaded_types)
                    checklist.append(
                        DocumentChecklistItem(
                            requirement_type=group_key,
                            document_name=opt.title(),
                            status="AVAILABLE" if found else "MISSING",
                            notes="Mandatory document",
                        )
                    )
            else:
                found = bool(uploaded_types & set(options)) or any(
                    any(opt in t for opt in options) for t in uploaded_types
                )
                checklist.append(
                    DocumentChecklistItem(
                        requirement_type=group_key,
                        document_name=group_key.replace("_", " ").title() + " (any one)",
                        status="AVAILABLE" if found else "MISSING",
                        notes="Any one of the listed documents is acceptable",
                    )
                )

        missing = sum(1 for i in checklist if i.status == "MISSING")
        needs_review = sum(1 for i in checklist if i.status == "NEEDS_REVIEW")

        return ValidationResponse(
            application_id=str(application_id),
            is_complete=(missing == 0),
            checklist=checklist,
            missing_count=missing,
            needs_review_count=needs_review,
        )
