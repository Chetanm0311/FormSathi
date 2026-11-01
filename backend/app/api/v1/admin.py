"""Admin endpoints: review queue, document validation agent, approve / reject.

Every route requires an admin (checked against the database on each request). Approving an
application makes a certificate PDF available to the applicant; the PDF itself is served by
GET /applications/{id}/certificate. In the demo, the admin plays the government officer and
all outcomes stay flagged as simulated.
"""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import admin_review_agent
from app.api.v1.dependencies import get_current_admin
from app.db.session import get_db
from app.models.application import Application, ApplicationStatusHistory, GovernmentSubmission
from app.models.service import GovernmentService
from app.models.user import User
from app.schemas.admin import (
    AdminApplicationDetail,
    AdminApplicationSummary,
    AdminDocument,
    AdminStats,
    AiReview,
    ApproveRequest,
    RejectRequest,
    TriageResult,
)
from app.schemas.application import StatusHistoryItem
from app.services.review_service import (
    APPROVED,
    PENDING_STATUSES,
    REJECTED,
    REVIEWABLE_STATUSES,
    STATUS_GROUPS,
    application_documents,
    review_application,
)
from app.storage.factory import get_storage_backend

router = APIRouter(prefix="/admin", tags=["admin"])

_MAX_QUEUE = 200
_MAX_TRIAGE = 50


# ── Helpers ───────────────────────────────────────────────────────────────────


def _summary(
    app: Application,
    service: GovernmentService,
    owner: User,
    submission: GovernmentSubmission | None,
) -> AdminApplicationSummary:
    data = app.application_data or {}
    return AdminApplicationSummary(
        id=app.id,
        service_code=service.service_code,
        service_name=service.service_name,
        applicant_name=str(data.get("applicant_name") or owner.name),
        applicant_email=owner.email,
        application_status=app.application_status,
        external_application_id=submission.external_application_id if submission else None,
        submitted_at=submission.submitted_at if submission else None,
        reviewed_at=app.reviewed_at,
        certificate_number=app.certificate_number,
        ai_recommendation=(app.ai_review or {}).get("recommendation"),
    )


async def _load(db: AsyncSession, application_id: uuid.UUID):
    """(application, service, owner, submission) for a reviewable application, or 404."""
    row = (
        await db.execute(
            select(Application, GovernmentService, User, GovernmentSubmission)
            .join(GovernmentService, GovernmentService.id == Application.service_id)
            .join(User, User.id == Application.user_id)
            .outerjoin(GovernmentSubmission, GovernmentSubmission.application_id == Application.id)
            .where(
                Application.id == application_id,
                Application.application_status.in_(REVIEWABLE_STATUSES),
            )
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return row


async def _detail(db: AsyncSession, application_id: uuid.UUID) -> AdminApplicationDetail:
    app, service, owner, submission = await _load(db, application_id)

    storage = get_storage_backend()
    documents = []
    for d in await application_documents(db, app.id):
        documents.append(
            AdminDocument(
                document_id=d.id,
                document_type=d.document_type,
                filename=d.original_filename if not d.is_deleted else f"{d.original_filename} (deleted by applicant)",
                verification_status=d.verification_status,
                download_url=None if d.is_deleted else await storage.get_signed_url(d.storage_reference),
            )
        )

    history_rows = await db.scalars(
        select(ApplicationStatusHistory)
        .where(ApplicationStatusHistory.application_id == app.id)
        .order_by(ApplicationStatusHistory.timestamp)
    )
    reviewer = await db.get(User, app.reviewed_by) if app.reviewed_by else None
    form_fields = {k: v for k, v in (app.application_data or {}).items() if k != "documents"}

    base = _summary(app, service, owner, submission)
    return AdminApplicationDetail(
        **base.model_dump(),
        form_fields=form_fields,
        documents=documents,
        history=[
            StatusHistoryItem(
                old_status=h.old_status, new_status=h.new_status, source=h.source, notes=h.notes, timestamp=h.timestamp
            )
            for h in history_rows
        ],
        review_notes=app.review_notes,
        reviewed_by_name=reviewer.name if reviewer else None,
        is_simulated=submission is None or submission.integration_mode == "MOCK",
        ai_review=AiReview(**app.ai_review) if app.ai_review else None,
    )


async def _run_agent(db: AsyncSession, app: Application, service: GovernmentService, *, use_llm: bool) -> None:
    """Run the review agent on one application and save its report on the record."""
    docs = [
        {
            "document_type": d.document_type,
            "filename": d.original_filename,
            "is_deleted": d.is_deleted,
            "extracted_data": d.extracted_data,
            "extraction_confidence": d.extraction_confidence,
        }
        for d in await application_documents(db, app.id)
    ]
    others = [
        {"status": s}
        for s in await db.scalars(
            select(Application.application_status).where(
                Application.user_id == app.user_id,
                Application.service_id == app.service_id,
                Application.id != app.id,
            )
        )
    ]
    fields = {k: v for k, v in (app.application_data or {}).items() if k != "documents"}
    report = await admin_review_agent.review(service.service_code, fields, docs, others, use_llm=use_llm)
    app.ai_review = report.model_dump(mode="json")
    await db.commit()


# ── Queue ─────────────────────────────────────────────────────────────────────


@router.get("/stats", response_model=AdminStats)
async def stats(db: AsyncSession = Depends(get_db), _admin: User = Depends(get_current_admin)):
    rows = (
        await db.execute(
            select(Application.application_status, func.count())
            .where(Application.application_status.in_(REVIEWABLE_STATUSES))
            .group_by(Application.application_status)
        )
    ).all()
    counts = {status: n for status, n in rows}
    pending = sum(counts.get(s, 0) for s in PENDING_STATUSES)
    approved, rejected = counts.get(APPROVED, 0), counts.get(REJECTED, 0)
    return AdminStats(pending=pending, approved=approved, rejected=rejected, total=pending + approved + rejected)


@router.get("/applications", response_model=list[AdminApplicationSummary])
async def list_applications(
    status: Literal["pending", "approved", "rejected", "all"] = Query("pending"),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    stmt = (
        select(Application, GovernmentService, User, GovernmentSubmission)
        .join(GovernmentService, GovernmentService.id == Application.service_id)
        .join(User, User.id == Application.user_id)
        .outerjoin(GovernmentSubmission, GovernmentSubmission.application_id == Application.id)
        .where(Application.application_status.in_(STATUS_GROUPS[status]))
        .limit(_MAX_QUEUE)
    )
    # Oldest waiting first for the work queue; most recent decisions first elsewhere.
    stmt = stmt.order_by(Application.created_at.asc() if status == "pending" else Application.created_at.desc())
    rows = (await db.execute(stmt)).all()
    return [_summary(*row) for row in rows]


@router.get("/applications/{application_id}", response_model=AdminApplicationDetail)
async def get_application(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    return await _detail(db, application_id)


# ── Review agent ──────────────────────────────────────────────────────────────


@router.post("/applications/{application_id}/ai-review", response_model=AdminApplicationDetail)
async def run_ai_review(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    """Run the validation agent (checks + LLM summary) and save its report. Advisory only."""
    app, service, _owner, _sub = await _load(db, application_id)
    if app.application_status not in PENDING_STATUSES:
        raise HTTPException(status_code=409, detail="This application has already been decided")
    await _run_agent(db, app, service, use_llm=True)
    return await _detail(db, application_id)


@router.post("/ai-review/pending", response_model=TriageResult)
async def triage_pending(db: AsyncSession = Depends(get_db), _admin: User = Depends(get_current_admin)):
    """Run the agent's fast, rule-based checks over pending applications that have no report yet.

    Skips the LLM summary so a whole queue is processed quickly; open an application to get
    the full written summary.
    """
    rows = (
        await db.execute(
            select(Application, GovernmentService)
            .join(GovernmentService, GovernmentService.id == Application.service_id)
            .where(Application.application_status.in_(PENDING_STATUSES))
            .order_by(Application.created_at.asc())
            .limit(_MAX_TRIAGE)
        )
    ).all()
    reviewed = skipped = 0
    for app, service in rows:
        if app.ai_review:
            skipped += 1
            continue
        await _run_agent(db, app, service, use_llm=False)
        reviewed += 1
    return TriageResult(reviewed=reviewed, skipped=skipped)


# ── Decisions ─────────────────────────────────────────────────────────────────


@router.post("/applications/{application_id}/approve", response_model=AdminApplicationDetail)
async def approve(
    application_id: uuid.UUID,
    req: ApproveRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Approve: records the decision and issues a certificate number (PDF is then downloadable)."""
    await review_application(db, application_id, admin, approve=True, notes=req.notes)
    return await _detail(db, application_id)


@router.post("/applications/{application_id}/reject", response_model=AdminApplicationDetail)
async def reject(
    application_id: uuid.UUID,
    req: RejectRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Reject, with a reason the applicant will see."""
    await review_application(db, application_id, admin, approve=False, notes=req.reason)
    return await _detail(db, application_id)
