"""Application lifecycle schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class CreateApplicationRequest(BaseModel):
    service_code: str  # INCOME_CERT | CASTE_CERT | NCL_CERT


class ApplicationResponse(BaseModel):
    id: UUID
    service_code: str
    service_name: str
    application_status: str
    application_data: Optional[dict] = None
    created_at: datetime
    updated_at: datetime


class ApplicationDraftResponse(BaseModel):
    application_id: str
    form_fields: dict
    missing_fields: list[str]
    ready_for_approval: bool


class ApproveApplicationRequest(BaseModel):
    approved: bool
    notes: Optional[str] = None


class SubmitApplicationResponse(BaseModel):
    application_id: str
    external_application_id: str
    portal: str
    status: str
    message: str
    # Always clearly labeled when simulated
    is_simulated: bool = True


class StatusHistoryItem(BaseModel):
    old_status: Optional[str]
    new_status: str
    source: str
    notes: Optional[str]
    timestamp: datetime


class ApplicationStatusResponse(BaseModel):
    application_id: str
    current_status: str
    is_simulated: bool
    history: list[StatusHistoryItem]
