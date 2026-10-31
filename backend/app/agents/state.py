"""Shared LangGraph state for the FormSathi multi-agent system.

All agents read from and write to FormSathiState.
The state is serializable to JSON for persistence in PostgreSQL.
"""

from enum import Enum
from typing import Annotated, Optional
from uuid import UUID

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel
from typing_extensions import TypedDict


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


class FormSathiState(TypedDict):
    """Typed LangGraph state shared across all agents."""

    # Conversation messages (LangGraph managed)
    messages: Annotated[list[BaseMessage], add_messages]

    # Session / user context
    session_id: str
    user_id: str
    language: str  # Language enum value

    # Certificate workflow
    certificate_type: Optional[str]  # CertificateType enum value
    application_id: Optional[str]
    current_step: str  # WorkflowStep enum value

    # Agent outputs (typed via Pydantic, serialized as dict for TypedDict)
    user_profile: Optional[dict]  # UserProfile.model_dump()
    eligibility_result: Optional[dict]  # EligibilityResult.model_dump()
    uploaded_documents: list[dict]  # list[DocumentRecord.model_dump()]
    validation_result: Optional[dict]  # ValidationResult.model_dump()
    application_draft: Optional[dict]  # ApplicationDraft.model_dump()

    # UX helpers
    pending_questions: list[str]
    suggested_documents: list[str]
    error: Optional[str]
