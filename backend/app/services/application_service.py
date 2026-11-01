"""Application business logic service."""

import uuid
from datetime import datetime, timedelta, timezone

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
from app.schemas.application import ApplicationDraftResponse, SubmitApplicationResponse
from app.services.portal_adapter import (
    PortalSubmission,
    PortalSubmissionError,
    get_portal_adapter,
)

_SUBMITTABLE_STATUSES = ("AWAITING_USER_APPROVAL", "READY_FOR_OFFICIAL_PORTAL")


class ApplicationService:
    async def generate_draft(
        self,
        application: Application,
        user: User,
        db: AsyncSession,
    ) -> ApplicationDraftResponse:
        """Build an application draft from the user's profile and uploaded documents."""
        service = await db.get(GovernmentService, application.service_id)
        profile = user.profile

        # Gather uploaded docs for this application
        docs = await db.scalars(
            select(UserDocument).where(
                UserDocument.user_id == user.id,
                UserDocument.is_deleted == False,  # noqa: E712
            )
        )

        form_fields: dict = {
            "applicant_name": user.name,
            "email": user.email,
            "state": profile.state if profile else None,
            "district": profile.district if profile else None,
            "address": profile.address if profile else None,
            "service": service.service_name if service else None,
        }

        # Merge extracted data from documents
        for doc in docs:
            if doc.extracted_data:
                form_fields[f"doc_{doc.document_type.lower()}"] = doc.extracted_data

        missing = [k for k, v in form_fields.items() if v is None]

        # Persist draft
        application.application_data = form_fields
        application.application_status = "DRAFT_READY"

        history = ApplicationStatusHistory(
            application_id=application.id,
            old_status="DOCUMENTS_VALIDATED",
            new_status="DRAFT_READY",
            source="SYSTEM",
        )
        db.add(history)
        await db.commit()

        return ApplicationDraftResponse(
            application_id=str(application.id),
            form_fields=form_fields,
            missing_fields=missing,
            ready_for_approval=(len(missing) == 0),
        )

    # ── Submission ────────────────────────────────────────────────────────

    async def submit_new(
        self,
        *,
        user: User,
        payload: dict,
        db: AsyncSession,
    ) -> SubmitApplicationResponse:
        """Create the application from a finished chat, then send it to the portal.

        `payload` = {"service_code", "form_fields", "documents": [{"document_id", ...}]}.
        Clicking "Submit application" in the chat is the user's approval, so the
        history records the draft → approved → submitted steps in order.
        """
        service = await db.scalar(
            select(GovernmentService).where(
                GovernmentService.service_code == payload["service_code"],
                GovernmentService.is_active == True,  # noqa: E712
            )
        )
        if not service:
            raise HTTPException(
                status_code=404, detail=f"Service '{payload['service_code']}' not found"
            )

        doc_refs: list[dict] = payload.get("documents", [])
        doc_ids = {uuid.UUID(d["document_id"]) for d in doc_refs}
        owned: list[UserDocument] = []
        if doc_ids:
            owned = list(
                await db.scalars(
                    select(UserDocument).where(
                        UserDocument.id.in_(doc_ids),
                        UserDocument.user_id == user.id,
                        UserDocument.is_deleted == False,  # noqa: E712
                    )
                )
            )
            if len(owned) != len(doc_ids):
                raise HTTPException(
                    status_code=409,
                    detail="One or more attached documents are no longer available. "
                    "Please re-attach them and try again.",
                )

        application = Application(
            user_id=user.id,
            service_id=service.id,
            application_status="AWAITING_USER_APPROVAL",
            application_data={
                **payload["form_fields"],
                "applicant_email": user.email,
                "documents": doc_refs,
            },
        )
        db.add(application)
        await db.flush()  # assigns application.id

        for doc in owned:
            db.add(
                ApplicationDocument(
                    application_id=application.id,
                    document_id=doc.id,
                    validation_status="VALIDATED",
                )
            )

        # Explicit, increasing timestamps: server-side now() is frozen for a whole
        # transaction, which would give every row below the same time and a random order.
        now = datetime.now(timezone.utc)
        steps = [
            (None, "INITIATED", "USER", "Application started in the assistant chat"),
            ("INITIATED", "DRAFT_READY", "SYSTEM", "All details collected and required documents validated"),
            ("DRAFT_READY", "AWAITING_USER_APPROVAL", "USER", "Applicant reviewed the summary and approved submission"),
        ]
        for i, (old, new, source, notes) in enumerate(steps):
            db.add(
                ApplicationStatusHistory(
                    application_id=application.id,
                    old_status=old,
                    new_status=new,
                    source=source,
                    notes=notes,
                    timestamp=now + timedelta(milliseconds=i),
                )
            )

        return await self._dispatch_to_portal(
            application,
            service,
            db,
            old_status="AWAITING_USER_APPROVAL",
            stamp=now + timedelta(milliseconds=len(steps)),
        )

    async def submit_existing(
        self, application: Application, db: AsyncSession
    ) -> SubmitApplicationResponse:
        """Submit an application that already exists and has been approved."""
        if application.application_status not in _SUBMITTABLE_STATUSES:
            raise HTTPException(
                status_code=400,
                detail="Application must be approved by user before submission",
            )
        service = await db.get(GovernmentService, application.service_id)
        return await self._dispatch_to_portal(
            application,
            service,
            db,
            old_status=application.application_status,
            stamp=datetime.now(timezone.utc),
        )

    async def _dispatch_to_portal(
        self,
        application: Application,
        service: GovernmentService,
        db: AsyncSession,
        *,
        old_status: str,
        stamp: datetime,
    ) -> SubmitApplicationResponse:
        """Hand the application to the configured portal adapter and record the result."""
        adapter = get_portal_adapter()
        data = application.application_data or {}
        raw_docs = data.get("documents", [])
        documents = raw_docs if isinstance(raw_docs, list) else []

        try:
            receipt = await adapter.submit(
                PortalSubmission(
                    application_id=str(application.id),
                    service_code=service.service_code,
                    applicant={k: v for k, v in data.items() if k != "documents"},
                    documents=documents,
                    user_approved=True,
                )
            )
        except PortalSubmissionError as exc:
            await db.rollback()  # nothing is saved if the portal did not accept it
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        db.add(
            GovernmentSubmission(
                application_id=application.id,
                integration_mode=adapter.integration_mode,
                external_application_id=receipt.external_application_id,
                submission_status=receipt.status,
                submitted_at=datetime.now(timezone.utc),
                response_metadata=receipt.metadata,
            )
        )

        new_status = "SUBMISSION_SIMULATED" if receipt.is_simulated else "SUBMITTED_CONFIRMED"
        application.application_status = new_status
        db.add(
            ApplicationStatusHistory(
                application_id=application.id,
                old_status=old_status,
                new_status=new_status,
                source="MOCK_PORTAL" if receipt.is_simulated else "GOVERNMENT_PORTAL",
                notes=f"Reference {receipt.external_application_id}",
                timestamp=stamp,
            )
        )
        await db.commit()

        return SubmitApplicationResponse(
            application_id=str(application.id),
            external_application_id=receipt.external_application_id,
            portal=receipt.portal,
            status=receipt.status,
            message=receipt.message,
            is_simulated=receipt.is_simulated,
        )
