"""Application lifecycle endpoints."""

import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.services.certificate_service import build_certificate_pdf
from app.services.review_service import build_certificate_data

router = APIRouter(prefix="/applications", tags=["applications"])


def _to_response(app: Application, service: GovernmentService) -> ApplicationResponse:
    return ApplicationResponse(
        id=app.id,
        service_code=service.service_code,
        service_name=service.service_name,
        application_status=app.application_status,
        application_data=app.application_data,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


@router.get("", response_model=list[ApplicationResponse])
async def list_applications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """The current user's applications, newest first — powers the tracking page."""
    rows = await db.execute(
        select(Application, GovernmentService)
        .join(GovernmentService, GovernmentService.id == Application.service_id)
        .where(Application.user_id == current_user.id)
        .order_by(Application.created_at.desc())
    )
    return [_to_response(app, service) for app, service in rows.all()]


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

    return _to_response(app, service)


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await _get_user_application(application_id, current_user.id, db)
    service = await db.get(GovernmentService, app.service_id)
    return _to_response(app, service)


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
    return _to_response(app, service)


@router.post("/{application_id}/submit", response_model=SubmitApplicationResponse)
async def submit_application(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Send an approved application to the configured government portal adapter.

    In demo mode (GOV_PORTAL_MODE=mock) this is stored in our database and clearly
    labelled SIMULATED — it is never a real government submission.
    """
    app = await _get_user_application(application_id, current_user.id, db)
    return await ApplicationService().submit_existing(app, db)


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
    submission = await db.scalar(
        select(GovernmentSubmission).where(GovernmentSubmission.application_id == application_id)
    )
    is_simulated = "SIMULATED" in app.application_status or (
        submission is not None and submission.integration_mode == "MOCK"
    )
    portal = (submission.response_metadata or {}).get("portal") if submission else None
    return ApplicationStatusResponse(
        application_id=str(app.id),
        current_status=app.application_status,
        is_simulated=is_simulated,
        history=history,
        external_application_id=submission.external_application_id if submission else None,
        portal=portal,
        submission_status=submission.submission_status if submission else None,
        submitted_at=submission.submitted_at if submission else None,
        reviewed_at=app.reviewed_at,
        review_notes=app.review_notes,
        certificate_number=app.certificate_number,
    )


@router.get("/{application_id}/certificate")
async def download_certificate(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """The approved application's certificate as a PDF. Only its owner or an admin may fetch it."""
    app = await db.scalar(select(Application).where(Application.id == application_id))
    # Same 404 for "doesn't exist" and "not yours", so ids can't be probed.
    if app is None or (app.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=404, detail="Application not found")

    data = await build_certificate_data(db, app)  # 409 unless approved
    pdf = await asyncio.to_thread(build_certificate_pdf, data)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{data.certificate_number}.pdf"'},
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
