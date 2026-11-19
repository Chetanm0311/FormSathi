"""Certificate Agent — runs one certificate's workflow as LangGraph nodes.

One class serves Income, Caste and Non-Creamy Layer. What differs between them is the
data in app/knowledge_base/rules/*.json, not code. Adding a new certificate means adding
a JSON file, not a new agent class.

Architecture:
  * Every decision is made by a deterministic validator (app.validation.*).
  * The LLM is asked ONLY to explain the validator's result in plain, friendly language.
  * If the LLM is unavailable, scripted fallbacks keep the flow working.

Role prompt: app/prompts/certificate_agent/role.md
Provider:    resolved via AGENT_LLM_OVERRIDES key "certificate", falling back to LLM_PROVIDER
"""

from functools import lru_cache

from langchain_core.messages import AIMessage

from app.agents.base import BaseAgent
from app.agents.state import FormSathiState
from app.core.logging import logger
from app.validation.checklist import build_document_checklist
from app.validation.eligibility import evaluate_eligibility
from app.validation.form_mapping import map_form_fields
from app.validation.models import (
    ApplicationDraft,
    EligibilityResult,
    UserProfile,
    ValidationResult,
    WorkflowStep,
)
from app.validation.rules import load_rules, normalize_service_code

_LANG_NAMES = {
    "en": "English",
    "hi": "Hindi (Devanagari)",
    "mr": "Marathi (Devanagari)",
}


class CertificateAgent(BaseAgent):
    """Workflow nodes for one certificate service (INCOME_CERT, CASTE_CERT or NCL_CERT)."""

    agent_name = "certificate"
    temperature = 0.2

    def __init__(self, service_code: str) -> None:
        super().__init__()
        self.service_code = normalize_service_code(service_code)
        self.rules = load_rules(self.service_code)  # raises UnknownServiceError if unsupported

    # ── Orchestrator-facing entry point ────────────────────────────────────

    def get_nodes(self) -> dict:
        """Return {node_name: callable} for registration in LangGraph."""
        prefix = self.service_code.lower()
        return {
            f"{prefix}_check_eligibility": self.node_check_eligibility,
            f"{prefix}_validate_documents": self.node_validate_documents,
            f"{prefix}_generate_draft": self.node_generate_draft,
            f"{prefix}_explain_portal": self.node_explain_portal,
        }

    # ── LangGraph nodes ────────────────────────────────────────────────────

    async def node_check_eligibility(self, state: FormSathiState) -> dict:
        """Step 1: deterministic eligibility → LLM explains the result."""
        profile = UserProfile(**(state.get("user_profile") or {}))

        # ── VALIDATION (deterministic) ──────────────────────────────────────
        result = evaluate_eligibility(self.service_code, profile)
        logger.info("[%s] eligibility outcome: %s", self.service_code, result.outcome)

        # ── AGENT (natural language only) ───────────────────────────────────
        reply = await self._llm_say(
            task=self._eligibility_task(result),
            context=self._service_context(state),
            fallback=self._eligibility_fallback(result),
            language=self._lang(state),
        )

        return {
            "eligibility_result": result.model_dump(),
            "current_step": WorkflowStep.ELIGIBILITY_ASSESSED.value,
            "messages": [AIMessage(content=reply)],
            "pending_questions": result.missing_information,
        }

    async def node_validate_documents(self, state: FormSathiState) -> dict:
        """Step 2: deterministic document checklist → LLM explains what's missing."""
        docs = state.get("uploaded_documents", [])

        # ── VALIDATION (deterministic) ──────────────────────────────────────
        result = build_document_checklist(self.service_code, docs)
        step = (
            WorkflowStep.DOCUMENTS_VALIDATED.value
            if result.is_complete
            else WorkflowStep.DOCUMENTS_PENDING.value
        )
        logger.info(
            "[%s] document checklist: %s/%s complete",
            self.service_code,
            len(result.checklist) - result.missing_count,
            len(result.checklist),
        )

        # ── AGENT (natural language only) ───────────────────────────────────
        reply = await self._llm_say(
            task=self._checklist_task(result),
            context=self._service_context(state),
            fallback=self._checklist_fallback(result),
            language=self._lang(state),
        )

        return {
            "validation_result": result.model_dump(),
            "current_step": step,
            "messages": [AIMessage(content=reply)],
        }

    async def node_generate_draft(self, state: FormSathiState) -> dict:
        """Step 3: deterministic form mapping → LLM confirms the draft is ready."""
        profile = UserProfile(**(state.get("user_profile") or {}))
        docs = state.get("uploaded_documents", [])

        # ── VALIDATION (deterministic) ──────────────────────────────────────
        draft = map_form_fields(self.service_code, profile, docs)
        logger.info(
            "[%s] draft: ready=%s, missing=%s",
            self.service_code,
            draft.ready_for_approval,
            draft.missing_fields,
        )

        # ── AGENT (natural language only) ───────────────────────────────────
        reply = await self._llm_say(
            task=self._draft_task(draft),
            context=self._service_context(state),
            fallback=self._draft_fallback(draft),
            language=self._lang(state),
        )

        return {
            "application_draft": draft.model_dump(),
            "current_step": WorkflowStep.DRAFT_READY.value,
            "messages": [AIMessage(content=reply)],
        }

    async def node_explain_portal(self, state: FormSathiState) -> dict:
        """Step 4: scripted portal link — no LLM needed here."""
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

    # ── LLM task descriptions ──────────────────────────────────────────────
    # These tell the LLM what to say. They reference outcome/counts but never
    # include personal data (names, income, addresses).

    def _eligibility_task(self, result: EligibilityResult) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if result.outcome == "POTENTIALLY_ELIGIBLE":
            return (
                f"The automated eligibility check PASSED for {service_name}. "
                "Write one encouraging sentence telling the applicant they appear eligible "
                "and that you're now checking their documents."
            )
        if result.outcome == "NOT_ELIGIBLE":
            # Pass only the count of failed conditions, not the actual values.
            failed_count = sum(1 for c in result.conditions if not c.satisfied)
            return (
                f"The automated eligibility check FAILED for {service_name}: "
                f"{failed_count} condition(s) not met. "
                "Write one empathetic sentence explaining they may not be eligible "
                "and suggest they review the official requirements."
            )
        # INSUFFICIENT_INFO
        missing_count = len(result.missing_information)
        return (
            f"The eligibility check needs {missing_count} more piece(s) of information "
            f"before it can assess {service_name} eligibility. "
            "Write one sentence asking the applicant to provide the missing details."
        )

    def _checklist_task(self, result: ValidationResult) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if result.is_complete:
            return (
                f"All required documents for {service_name} are present. "
                "Write one sentence confirming the document checklist is complete "
                "and that you're generating the application draft."
            )
        total = len(result.checklist)
        present = total - result.missing_count
        # Give the LLM the exact document names so it cannot hallucinate placeholders.
        missing_names = ", ".join(
            item["document_name"]
            for item in result.checklist
            if item["status"] == "MISSING"
        )
        return (
            f"{present} of {total} required documents for {service_name} are present. "
            f"Still missing: {missing_names}. "
            "Write one sentence asking the applicant to upload the missing documents listed above. "
            "Name the documents exactly as listed — do not invent, paraphrase or add brackets."
        )

    def _draft_task(self, draft: ApplicationDraft) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if draft.ready_for_approval:
            return (
                f"The {service_name} application draft is complete and ready for the applicant's review. "
                "Write one sentence inviting them to review and approve the draft."
            )
        missing_count = len(draft.missing_fields)
        return (
            f"The {service_name} draft is almost ready but {missing_count} field(s) are still missing. "
            "Write one sentence explaining that a few fields still need to be filled in."
        )

    # ── Scripted fallbacks ─────────────────────────────────────────────────
    # Used when the LLM is unavailable. These must always work.

    def _eligibility_fallback(self, result: EligibilityResult) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if result.outcome == "POTENTIALLY_ELIGIBLE":
            return (
                f"Based on the information you've provided, you appear potentially eligible "
                f"for {service_name}. Let's move on to document verification."
            )
        if result.outcome == "NOT_ELIGIBLE":
            reasons = "; ".join(c.explanation for c in result.conditions if not c.satisfied)
            return (
                f"Based on the information provided, you may not be eligible for "
                f"{service_name}. Reason: {reasons}"
            )
        missing = ", ".join(result.missing_information)
        return (
            f"I need a bit more information to assess your eligibility for {service_name}. "
            f"Could you please provide: {missing}?"
        )

    def _checklist_fallback(self, result: ValidationResult) -> str:
        if result.is_complete:
            return "All required documents are available. Generating your application draft now."
        missing = [item["document_name"] for item in result.checklist if item["status"] == "MISSING"]
        return (
            f"Your document checklist is {len(result.checklist) - result.missing_count} of "
            f"{len(result.checklist)} complete. "
            f"Missing: {', '.join(missing)}. Please upload them to continue."
        )

    def _draft_fallback(self, draft: ApplicationDraft) -> str:
        service_name = self.rules.get("service_name", self.service_code)
        if draft.ready_for_approval:
            return (
                f"Your {service_name} application draft is ready! "
                "Please review the details below and click 'Approve' when you're satisfied."
            )
        missing = ", ".join(draft.missing_fields)
        return f"Your draft is almost ready. The following fields still need your input: {missing}"

    # ── Shared context (anonymised) ────────────────────────────────────────

    def _service_context(self, state: FormSathiState) -> str:
        """Anonymised context for the LLM — no personal data."""
        parts = [
            f"Certificate: {self.rules.get('service_name', self.service_code)}",
            f"Stage: {state.get('current_step', '')}",
        ]
        collected_keys = sorted((state.get("user_profile") or {}).keys())
        if collected_keys:
            parts.append(f"Fields collected: {', '.join(collected_keys)}")
        doc_types = [d.get("document_type", "") for d in (state.get("uploaded_documents") or [])]
        if doc_types:
            parts.append(f"Documents attached: {', '.join(doc_types)}")
        return "\n".join(parts)

    @staticmethod
    def _lang(state: FormSathiState) -> str:
        return _LANG_NAMES.get(state.get("language", "en"), "English")


@lru_cache(maxsize=None)
def get_certificate_agent(service_code: str) -> CertificateAgent:
    """One shared agent per certificate (lru_cached)."""
    return CertificateAgent(service_code)
