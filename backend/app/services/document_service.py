"""Document processing service — OCR extraction and validation."""

import os
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.document import UserDocument
from app.schemas.document import (
    DocumentChecklistItem,
    ExtractionResult,
    ValidationResponse,
)
from app.storage.factory import get_storage_backend


class DocumentService:
    """Handles OCR extraction and document checklist validation."""

    async def extract(self, doc: UserDocument) -> ExtractionResult:
        """Run OCR on a stored document and return structured fields."""
        storage = get_storage_backend()
        signed_url = await storage.get_signed_url(doc.storage_reference)

        # Attempt PaddleOCR extraction
        extracted: dict[str, Any] = {}
        confidence = 0.0
        needs_verification = True

        try:
            from paddleocr import PaddleOCR

            ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            # For local storage, read from filesystem
            local_path = self._resolve_local_path(doc.storage_reference)
            if local_path and os.path.exists(local_path):
                result = ocr.ocr(local_path, cls=True)
                extracted = self._parse_ocr_result(result)
                confidence = self._estimate_confidence(result)
                needs_verification = confidence < 0.85
            else:
                logger.warning("OCR: local file not found, skipping: %s", doc.storage_reference)
        except ImportError:
            logger.warning("PaddleOCR not installed; returning empty extraction")
        except Exception as exc:
            logger.error("OCR extraction failed: %s", exc)

        return ExtractionResult(
            document_id=str(doc.id),
            document_type=doc.document_type,
            extracted_fields=extracted,
            confidence=confidence,
            needs_verification=needs_verification,
        )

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
            from fastapi import HTTPException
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
