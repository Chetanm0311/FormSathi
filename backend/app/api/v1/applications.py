"""Application lifecycle endpoints."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.dependencies import get_current_user
from app.db.session import get_db
from app.models.application import (
    Application,
    ApplicationStatusHistory,
    GovernmentSubmission,
)
from app.models.service import GovernmentService
from app.models.user import User
from app.schemas.application import (
    ApplicationDraftResponse,
    ApplicationResponse,
    ApplicationStatusResponse,
    ApproveApplicationRequest,
    CreateApplicationRequest,
    StatusHistoryItem,
    SubmitApplicationResponse,
)
from app.services.application_service import ApplicationService

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("", response_model=ApplicationResponse, status_code=201)
async def create_application(
    req: CreateApplicationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = await db.scalar(
        select(GovernmentService).where(
            GovernmentService.service_code == req.service_code,
            GovernmentService.is_active == True,  # noqa: E712
        )
    )
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{req.service_code}' not found")

    app = Application(
        user_id=current_user.id,
        service_id=service.id,
        application_status="INITIATED",
    )
    db.add(app)
    await db.flush()

    history = ApplicationStatusHistory(
        application_id=app.id,
        old_status=None,
        new_status="INITIATED",
        source="USER",
    )
    db.add(history)
    await db.commit()
    await db.refresh(app)

    return ApplicationResponse(
        id=app.id,
        service_code=service.service_code,
        service_name=service.service_name,
        application_status=app.application_status,
        application_data=app.application_data,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await _get_user_application(application_id, current_user.id, db)
    service = await db.get(GovernmentService, app.service_id)
    return ApplicationResponse(
        id=app.id,
        service_code=service.service_code,
        service_name=service.service_name,
        application_status=app.application_status,
        application_data=app.application_data,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


@router.post("/{application_id}/draft", response_model=ApplicationDraftResponse)
async def generate_draft(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await _get_user_application(application_id, current_user.id, db)
    svc = ApplicationService()
    return await svc.generate_draft(app, current_user, db)


@router.post("/{application_id}/approve", response_model=ApplicationResponse)
async def approve_application(
    application_id: uuid.UUID,
    req: ApproveApplicationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await _get_user_application(application_id, current_user.id, db)
    if app.application_status not in ("DRAFT_READY", "AWAITING_USER_APPROVAL"):
        raise HTTPException(status_code=400, detail="Application is not ready for approval")

    old_status = app.application_status
    new_status = "AWAITING_USER_APPROVAL" if req.approved else "DRAFT_READY"
    app.application_status = new_status

    history = ApplicationStatusHistory(
        application_id=app.id,
        old_status=old_status,
        new_status=new_status,
        source="USER",
        notes=req.notes,
    )
    db.add(history)
    await db.commit()
    await db.refresh(app)

    service = await db.get(GovernmentService, app.service_id)
    return ApplicationResponse(
        id=app.id,
        service_code=service.service_code,
        service_name=service.service_name,
        application_status=app.application_status,
        application_data=app.application_data,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


@router.post("/{application_id}/submit", response_model=SubmitApplicationResponse)
async def submit_application(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mock government submission — clearly labeled as SIMULATED."""
    app = await _get_user_application(application_id, current_user.id, db)
    if app.application_status not in ("AWAITING_USER_APPROVAL", "READY_FOR_OFFICIAL_PORTAL"):
        raise HTTPException(
            status_code=400,
            detail="Application must be approved by user before submission",
        )

    # Mock government portal response
    external_id = f"FS-MH-{datetime.now(timezone.utc).year}-{str(application_id)[:8].upper()}"
    mock_response = {
        "portal": "AapleSarkar_SIMULATOR",
        "status": "SIMULATED_SUCCESS",
        "message": "Demo application received by mock government portal",
        "simulated": True,
    }

    submission = GovernmentSubmission(
        application_id=app.id,
        integration_mode="MOCK",
        external_application_id=external_id,
        submission_status="SIMULATED_SUCCESS",
        submitted_at=datetime.now(timezone.utc),
        response_metadata=mock_response,
    )
    db.add(submission)
    app.application_status = "SUBMISSION_SIMULATED"

    history = ApplicationStatusHistory(
        application_id=app.id,
        old_status="AWAITING_USER_APPROVAL",
        new_status="SUBMISSION_SIMULATED",
        source="MOCK_PORTAL",
        notes="Submitted to mock government portal",
    )
    db.add(history)
    await db.commit()

    return SubmitApplicationResponse(
        application_id=str(app.id),
        external_application_id=external_id,
        portal="AapleSarkar_SIMULATOR",
        status="SIMULATED_SUCCESS",
        message="⚠️ SIMULATED: This is a demo submission, NOT an actual government submission.",
        is_simulated=True,
    )


@router.get("/{application_id}/status", response_model=ApplicationStatusResponse)
async def get_application_status(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await _get_user_application(application_id, current_user.id, db)
    history_records = await db.scalars(
        select(ApplicationStatusHistory)
        .where(ApplicationStatusHistory.application_id == application_id)
        .order_by(ApplicationStatusHistory.timestamp)
    )
    history = [
        StatusHistoryItem(
            old_status=h.old_status,
            new_status=h.new_status,
            source=h.source,
            notes=h.notes,
            timestamp=h.timestamp,
        )
        for h in history_records
    ]
    is_simulated = "SIMULATED" in app.application_status
    return ApplicationStatusResponse(
        application_id=str(app.id),
        current_status=app.application_status,
        is_simulated=is_simulated,
        history=history,
    )


# ── Helper ──────────────────────────────────────────────────────────────────────


async def _get_user_application(
    application_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession
) -> Application:
    app = await db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == user_id,
        )
    )
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app
