"""Admin review request/response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.application import StatusHistoryItem


class AiFinding(BaseModel):
    check: str
    status: str  # PASS | WARN | FAIL | INFO
    detail: str


class AiReview(BaseModel):
    """The admin agent's report. Advisory: the admin makes the decision."""

    recommendation: str  # APPROVE | REJECT | NEEDS_ATTENTION
    summary: str
    suggested_note: str
    findings: list[AiFinding]
    generated_at: datetime
    used_llm: bool = False


class AdminApplicationSummary(BaseModel):
    id: UUID
    service_code: str
    service_name: str
    applicant_name: Optional[str] = None
    applicant_email: Optional[str] = None
    application_status: str
    external_application_id: Optional[str] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    certificate_number: Optional[str] = None
    ai_recommendation: Optional[str] = None  # from the saved agent report, if any


class AdminDocument(BaseModel):
    document_id: UUID
    document_type: str
    filename: str
    verification_status: str
    download_url: Optional[str] = None


class AdminApplicationDetail(AdminApplicationSummary):
    form_fields: dict = {}
    documents: list[AdminDocument] = []
    history: list[StatusHistoryItem] = []
    review_notes: Optional[str] = None
    reviewed_by_name: Optional[str] = None
    is_simulated: bool = True
    ai_review: Optional[AiReview] = None


class TriageResult(BaseModel):
    reviewed: int  # applications the agent just checked
    skipped: int  # already had a report


class ApproveRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)


class RejectRequest(BaseModel):
    # A rejection must say why — the applicant sees this text.
    reason: str = Field(min_length=3, max_length=1000)


class AdminStats(BaseModel):
    pending: int
    approved: int
    rejected: int
    total: int
