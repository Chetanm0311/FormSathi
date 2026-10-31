"""Abstract base class for certificate-specific agents.

Each certificate agent (income, caste, NCL) inherits from this and
implements the certificate-specific workflow nodes.
"""

import json
import os
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Optional

from langchain_core.messages import AIMessage

from app.agents.state import (
    ApplicationDraft,
    EligibilityResult,
    FormSathiState,
    UserProfile,
    ValidationResult,
    WorkflowStep,
)
from app.core.config import settings
from app.core.logging import logger

if TYPE_CHECKING:
    from langchain_core.language_models.chat_models import BaseChatModel


def _load_rules(service_code: str) -> dict:
    """Load JSON eligibility/document rules for the given service code."""
    rules_dir = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "rules")
    filename = f"{service_code.lower().replace('_cert', '')}_rules.json"
    path = os.path.join(rules_dir, filename)
    with open(path) as f:
        return json.load(f)


class BaseCertAgent(ABC):
    """
    Base class for certificate-specific agents.

    Sub-class and implement:
      - service_code: str
      - _evaluate_eligibility()
      - _build_document_checklist()
      - _map_form_fields()
    """

    service_code: str  # must be set by subclass

    def __init__(self) -> None:
        self.rules = _load_rules(self.service_code)
        self._llm: Optional["BaseChatModel"] = None

    @property
    def llm(self) -> "BaseChatModel":
        """Lazy-load the configured LLM (Ollama or OpenAI) so that unit tests
        that only test deterministic methods don't require a live LLM."""
        if self._llm is None:
            from app.core.llm import get_llm  # noqa: PLC0415
            self._llm = get_llm(temperature=0.2)
        return self._llm

    # ── Orchestrator-facing entry point ────────────────────────────────────

    def get_nodes(self) -> dict[str, Any]:
        """Return a dict of node_name → callable for registration in LangGraph."""
        return {
            f"{self.service_code.lower()}_check_eligibility": self.node_check_eligibility,
            f"{self.service_code.lower()}_validate_documents": self.node_validate_documents,
            f"{self.service_code.lower()}_generate_draft": self.node_generate_draft,
            f"{self.service_code.lower()}_explain_portal": self.node_explain_portal,
        }

    # ── LangGraph nodes ────────────────────────────────────────────────────

    async def node_check_eligibility(self, state: FormSathiState) -> dict:
        profile = UserProfile(**(state.get("user_profile") or {}))
        result = self._evaluate_eligibility(profile)
        reply = self._eligibility_reply(result)
        logger.info("[%s] eligibility outcome: %s", self.service_code, result.outcome)
        return {
            "eligibility_result": result.model_dump(),
            "current_step": WorkflowStep.ELIGIBILITY_ASSESSED.value,
            "messages": [AIMessage(content=reply)],
            "pending_questions": result.missing_information,
        }

    async def node_validate_documents(self, state: FormSathiState) -> dict:
        docs = state.get("uploaded_documents", [])
        result = self._build_document_checklist(docs)
        reply = self._validation_reply(result)
        step = (
            WorkflowStep.DOCUMENTS_VALIDATED.value
            if result.is_complete
            else WorkflowStep.DOCUMENTS_PENDING.value
        )
        return {
            "validation_result": result.model_dump(),
            "current_step": step,
            "messages": [AIMessage(content=reply)],
        }

    async def node_generate_draft(self, state: FormSathiState) -> dict:
        profile = UserProfile(**(state.get("user_profile") or {}))
        docs = state.get("uploaded_documents", [])
        draft = self._map_form_fields(profile, docs)
        reply = self._draft_reply(draft)
        return {
            "application_draft": draft.model_dump(),
            "current_step": WorkflowStep.DRAFT_READY.value,
            "messages": [AIMessage(content=reply)],
        }

    async def node_explain_portal(self, state: FormSathiState) -> dict:
        portal_url = self.rules.get("official_portal", "https://aaplesarkar.mahaonline.gov.in/")
        service_name = self.rules.get("service_name", self.service_code)
        reply = (
            f"Your {service_name} application draft is ready. "
            f"Please visit the official Aaple Sarkar portal to submit:\n"
            f"{portal_url}\n\n"
            "I'll guide you through each field. Let me know when you're on the portal."
        )
        return {
            "current_step": WorkflowStep.READY_FOR_PORTAL.value,
            "messages": [AIMessage(content=reply)],
        }

    # ── Abstract methods (implement per certificate) ──────────────────────

    @abstractmethod
    def _evaluate_eligibility(self, profile: UserProfile) -> EligibilityResult:
        """Deterministic rule evaluation — no LLM inference for eligibility."""

    @abstractmethod
    def _build_document_checklist(self, docs: list[dict]) -> ValidationResult:
        """Check uploaded docs against the official requirements."""

    @abstractmethod
    def _map_form_fields(self, profile: UserProfile, docs: list[dict]) -> ApplicationDraft:
        """Map profile + docs to application form fields."""

    # ── Helper methods ─────────────────────────────────────────────────────

    def _eligibility_reply(self, result: EligibilityResult) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if result.outcome == "POTENTIALLY_ELIGIBLE":
            return (
                f"Great news! Based on the information you've provided, "
                f"you appear to be potentially eligible for {service_name}. "
                f"Let's move on to document verification."
            )
        elif result.outcome == "NOT_ELIGIBLE":
            reasons = "; ".join(
                c.explanation for c in result.conditions if not c.satisfied
            )
            return f"Based on the information provided, you may not be eligible for {service_name}. Reason: {reasons}"
        else:
            missing = ", ".join(result.missing_information)
            return (
                f"I need a bit more information to assess your eligibility for {service_name}. "
                f"Could you please provide: {missing}?"
            )

    def _validation_reply(self, result: ValidationResult) -> str:
        if result.is_complete:
            return "All required documents are available. Generating your application draft now."
        missing = [
            item["document_name"]
            for item in result.checklist
            if item["status"] == "MISSING"
        ]
        return (
            f"Your document checklist is {len(result.checklist) - result.missing_count} of "
            f"{len(result.checklist)} complete. "
            f"Missing: {', '.join(missing)}. Please upload them to continue."
        )

    def _draft_reply(self, draft: ApplicationDraft) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if draft.ready_for_approval:
            return (
                f"Your {service_name} application draft is ready! "
                "Please review the details below and click 'Approve' when you're satisfied."
            )
        missing = ", ".join(draft.missing_fields)
        return (
            f"Your draft is almost ready. The following fields still need your input: {missing}"
        )
