"""Application business logic service."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application, ApplicationStatusHistory
from app.models.document import UserDocument
from app.models.service import GovernmentService
from app.models.user import User
from app.schemas.application import ApplicationDraftResponse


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
