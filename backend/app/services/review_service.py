"""Admin review of submitted applications: approve (→ certificate) or reject.

In the demo, the admin plays the part of the government officer. All outcomes are therefore
still flagged as simulated by the API (the submission record's integration_mode is MOCK).
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import (
    Application,
    ApplicationDocument,
    ApplicationStatusHistory,
    GovernmentSubmission,
)
from app.models.document import UserDocument
from app.models.service import GovernmentService
from app.models.user import User
from app.services.certificate_service import CertificateData, make_certificate_number

# Submitted and waiting for an admin decision.
PENDING_STATUSES = ("SUBMISSION_SIMULATED", "UNDER_REVIEW")
APPROVED = "APPROVED"
REJECTED = "REJECTED"
# Everything an admin can see in their queue (applications that were never submitted aren't).
REVIEWABLE_STATUSES = PENDING_STATUSES + (APPROVED, REJECTED)

STATUS_GROUPS: dict[str, tuple[str, ...]] = {
    "pending": PENDING_STATUSES,
    "approved": (APPROVED,),
    "rejected": (REJECTED,),
    "all": REVIEWABLE_STATUSES,
}


async def review_application(
    db: AsyncSession,
    application_id: uuid.UUID,
    admin: User,
    *,
    approve: bool,
    notes: Optional[str],
) -> Application:
    """Record an admin decision. Only a pending application can be decided, exactly once."""
    # Lock the row so two admins (or a double click) can't both decide the same application.
    application = await db.scalar(
        select(Application).where(Application.id == application_id).with_for_update()
    )
    if application is None or application.application_status not in REVIEWABLE_STATUSES:
        raise HTTPException(status_code=404, detail="Application not found")
    if application.application_status not in PENDING_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"This application was already {application.application_status.lower()}.",
        )

    now = datetime.now(timezone.utc)
    old_status = application.application_status
    new_status = APPROVED if approve else REJECTED
    clean_notes = (notes or "").strip() or None

    application.application_status = new_status
    application.reviewed_by = admin.id
    application.reviewed_at = now
    application.review_notes = clean_notes
    if approve:
        application.certificate_number = make_certificate_number(application.id, now.year)

    db.add(
        ApplicationStatusHistory(
            application_id=application.id,
            old_status=old_status,
            new_status=new_status,
            source="ADMIN",
            notes=clean_notes or ("Approved by admin" if approve else "Rejected by admin"),
            timestamp=now,
        )
    )
    await db.commit()
    await db.refresh(application)
    return application


async def application_documents(db: AsyncSession, application_id: uuid.UUID) -> list[UserDocument]:
    """The documents attached to an application (the evidence the admin reviews)."""
    rows = await db.scalars(
        select(UserDocument)
        .join(ApplicationDocument, ApplicationDocument.document_id == UserDocument.id)
        .where(ApplicationDocument.application_id == application_id)
        .order_by(UserDocument.uploaded_at)
    )
    return list(rows)


async def build_certificate_data(db: AsyncSession, application: Application) -> CertificateData:
    """Gather everything the PDF needs from the stored record. Only valid once approved."""
    if application.application_status != APPROVED or not application.certificate_number:
        raise HTTPException(status_code=409, detail="No certificate: this application is not approved")

    service = await db.get(GovernmentService, application.service_id)
    reviewer = await db.get(User, application.reviewed_by) if application.reviewed_by else None
    submission = await db.scalar(
        select(GovernmentSubmission).where(GovernmentSubmission.application_id == application.id)
    )
    docs = await application_documents(db, application.id)
    fields = application.application_data or {}

    return CertificateData(
        certificate_number=application.certificate_number,
        service_code=service.service_code,
        service_name=service.service_name,
        applicant_name=str(fields.get("applicant_name") or ""),
        state=str(fields.get("state") or ""),
        district=str(fields.get("district") or ""),
        address=str(fields.get("address") or ""),
        application_reference=submission.external_application_id if submission else "",
        issued_at=application.reviewed_at,
        issued_by=reviewer.name if reviewer else "",
        form_fields=fields,
        documents=[{"document_type": d.document_type, "filename": d.original_filename} for d in docs],
    )
