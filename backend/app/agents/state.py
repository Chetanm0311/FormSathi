"""Shared LangGraph state for the FormSathi multi-agent system.

All agents read from and write to FormSathiState.
The state is serializable to JSON for persistence in PostgreSQL.

The plain data types (UserProfile, EligibilityResult, ...) are defined in
app.validation.models, so the deterministic validators can use them without importing
LangGraph. They are re-exported here so `from app.agents.state import UserProfile` works.
"""

from typing import Annotated, Optional

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from app.validation.models import (  # noqa: F401  (re-exported)
    ApplicationDraft,
    CertificateType,
    DocumentRecord,
    EligibilityConditionResult,
    EligibilityResult,
    Language,
    UserProfile,
    ValidationResult,
    WorkflowStep,
)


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
