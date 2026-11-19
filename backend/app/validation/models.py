"""Plain data types shared by the validators and the agents.

They live here, not in app/agents/state.py, so that validators can use them without
importing LangGraph or LangChain (the validation package must stay free of those; see
tests/test_validation_boundary.py). app/agents/state.py re-exports them, so existing
`from app.agents.state import UserProfile` imports keep working.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel


class CertificateType(str, Enum):
    INCOME_CERT = "INCOME_CERT"
    CASTE_CERT = "CASTE_CERT"
    NCL_CERT = "NCL_CERT"
    UNKNOWN = "UNKNOWN"


class Language(str, Enum):
    EN = "en"
    HI = "hi"
    MR = "mr"


class WorkflowStep(str, Enum):
    GREETING = "GREETING"
    SERVICE_IDENTIFIED = "SERVICE_IDENTIFIED"
    ELIGIBILITY_PENDING = "ELIGIBILITY_PENDING"
    ELIGIBILITY_ASSESSED = "ELIGIBILITY_ASSESSED"
    DOCUMENTS_PENDING = "DOCUMENTS_PENDING"
    DOCUMENTS_UPLOADED = "DOCUMENTS_UPLOADED"
    DOCUMENTS_VALIDATED = "DOCUMENTS_VALIDATED"
    DRAFT_READY = "DRAFT_READY"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    READY_FOR_PORTAL = "READY_FOR_PORTAL"
    COMPLETE = "COMPLETE"


class EligibilityConditionResult(BaseModel):
    condition: str
    satisfied: bool
    explanation: str


class EligibilityResult(BaseModel):
    outcome: str  # POTENTIALLY_ELIGIBLE | NOT_ELIGIBLE | INSUFFICIENT_INFO
    conditions: list[EligibilityConditionResult]
    explanation: str
    missing_information: list[str]
    evaluated_by: str = "RULES_ENGINE"


class DocumentRecord(BaseModel):
    document_id: str
    document_type: str
    filename: str
    verification_status: str
    extracted_data: Optional[dict] = None


class ValidationResult(BaseModel):
    is_complete: bool
    checklist: list[dict]
    missing_count: int
    needs_review_count: int


class ApplicationDraft(BaseModel):
    form_fields: dict
    missing_fields: list[str]
    ready_for_approval: bool


class UserProfile(BaseModel):
    name: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    address: Optional[str] = None
    caste_category: Optional[str] = None
    caste_name: Optional[str] = None
    has_caste_certificate: Optional[bool] = None
    annual_family_income: Optional[float] = None
    extra_fields: dict = {}
