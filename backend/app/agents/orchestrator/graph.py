"""FormSathi Orchestrator — LangGraph multi-agent coordinator.

How routing works:
  1. The graph always enters at identify_service.
  2. _route_after_identify reads current_step + certificate_type from state and
     jumps to the right node — so an already-progressed session continues from where
     it left off rather than replaying from the beginning.
  3. Each certificate has four nodes with conditional progression:
       check_eligibility → validate_documents →(complete?)→ generate_draft → explain_portal
                                              → END (pause for document uploads)
  4. guide_portal is reached when the draft is ready and approved.

All decisions come from app.validation.  Agents only call validators and ask the LLM
to explain the results in plain language (with scripted fallbacks).
"""

from langgraph.graph import END, StateGraph

from app.agents.certificate_agent import get_certificate_agent
from app.agents.navigation_agent import NavigationAgent
from app.agents.state import FormSathiState
from app.validation.models import CertificateType, WorkflowStep

# ── Agent instances (module-level singletons) ──────────────────────────────────

_nav = NavigationAgent()
_income = get_certificate_agent(CertificateType.INCOME_CERT.value)
_caste = get_certificate_agent(CertificateType.CASTE_CERT.value)
_ncl = get_certificate_agent(CertificateType.NCL_CERT.value)

# ── Router functions ─────────────────────────────────────────────────────────


def _route_after_identify(state: FormSathiState) -> str:
    """Decide which node to run next, based on what the session has already done."""
    cert_type = state.get("certificate_type") or CertificateType.UNKNOWN.value
    step = state.get("current_step") or WorkflowStep.GREETING.value

    # Still don't know which certificate — end this invocation, wait for next user message
    if cert_type == CertificateType.UNKNOWN.value:
        return END

    prefix = cert_type.lower()

    if step in (WorkflowStep.SERVICE_IDENTIFIED.value, WorkflowStep.GREETING.value):
        return f"{prefix}_check_eligibility"

    # ELIGIBILITY_PENDING means all eligibility fields were just collected — run the check
    if step in (WorkflowStep.ELIGIBILITY_PENDING.value, WorkflowStep.ELIGIBILITY_ASSESSED.value):
        elig = state.get("eligibility_result") or {}
        outcome = elig.get("outcome", "")
        if outcome == "NOT_ELIGIBLE":
            return END
        if outcome == "POTENTIALLY_ELIGIBLE":
            return f"{prefix}_validate_documents"
        # INSUFFICIENT_INFO or no result yet — run the check
        return f"{prefix}_check_eligibility"

    if step in (WorkflowStep.DOCUMENTS_VALIDATED.value,):
        return f"{prefix}_generate_draft"

    if step == WorkflowStep.DRAFT_READY.value:
        return "guide_portal"

    if step in (
        WorkflowStep.DOCUMENTS_PENDING.value,
        WorkflowStep.DOCUMENTS_UPLOADED.value,
        WorkflowStep.AWAITING_APPROVAL.value,
        WorkflowStep.READY_FOR_PORTAL.value,
        WorkflowStep.COMPLETE.value,
    ):
        return END

    # Unknown/unexpected step — fall back to discovery
    return END


def _route_after_check_eligibility(state: FormSathiState) -> str:
    """After checking eligibility: only proceed to documents if potentially eligible."""
    elig = state.get("eligibility_result") or {}
    outcome = elig.get("outcome", "INSUFFICIENT_INFO")
    cert_type = state.get("certificate_type", "")
    if outcome == "POTENTIALLY_ELIGIBLE" and cert_type:
        return f"{cert_type.lower()}_validate_documents"
    # NOT_ELIGIBLE or INSUFFICIENT_INFO — stop and let the conversation collect more info
    return END


def _route_after_validate_documents(state: FormSathiState) -> str:
    """After checking documents: proceed to draft only when checklist is complete."""
    step = state.get("current_step", "")
    cert_type = state.get("certificate_type", "")
    if step == WorkflowStep.DOCUMENTS_VALIDATED.value and cert_type:
        return f"{cert_type.lower()}_generate_draft"
    # DOCUMENTS_PENDING or DOCUMENTS_UPLOADED — wait for the user to upload
    return END


# ── Graph construction ─────────────────────────────────────────────────────────


def build_orchestrator() -> StateGraph:
    graph = StateGraph(FormSathiState)

    # ── Navigation nodes
    graph.add_node("identify_service", _nav.node_identify_service)
    graph.add_node("guide_portal", _nav.node_guide_portal)

    # ── Income cert nodes
    graph.add_node("income_cert_check_eligibility", _income.node_check_eligibility)
    graph.add_node("income_cert_validate_documents", _income.node_validate_documents)
    graph.add_node("income_cert_generate_draft", _income.node_generate_draft)
    graph.add_node("income_cert_explain_portal", _income.node_explain_portal)

    # ── Caste cert nodes
    graph.add_node("caste_cert_check_eligibility", _caste.node_check_eligibility)
    graph.add_node("caste_cert_validate_documents", _caste.node_validate_documents)
    graph.add_node("caste_cert_generate_draft", _caste.node_generate_draft)
    graph.add_node("caste_cert_explain_portal", _caste.node_explain_portal)

    # ── NCL cert nodes
    graph.add_node("ncl_cert_check_eligibility", _ncl.node_check_eligibility)
    graph.add_node("ncl_cert_validate_documents", _ncl.node_validate_documents)
    graph.add_node("ncl_cert_generate_draft", _ncl.node_generate_draft)
    graph.add_node("ncl_cert_explain_portal", _ncl.node_explain_portal)

    # ── Entry point
    graph.set_entry_point("identify_service")

    # ── Routing from identify_service
    graph.add_conditional_edges(
        "identify_service",
        _route_after_identify,
        {
            "income_cert_check_eligibility": "income_cert_check_eligibility",
            "caste_cert_check_eligibility": "caste_cert_check_eligibility",
            "ncl_cert_check_eligibility": "ncl_cert_check_eligibility",
            "income_cert_validate_documents": "income_cert_validate_documents",
            "caste_cert_validate_documents": "caste_cert_validate_documents",
            "ncl_cert_validate_documents": "ncl_cert_validate_documents",
            "income_cert_generate_draft": "income_cert_generate_draft",
            "caste_cert_generate_draft": "caste_cert_generate_draft",
            "ncl_cert_generate_draft": "ncl_cert_generate_draft",
            "guide_portal": "guide_portal",
            END: END,
        },
    )

    # ── Income cert: check_eligibility → validate (only if eligible), conditional after validate
    graph.add_conditional_edges(
        "income_cert_check_eligibility",
        _route_after_check_eligibility,
        {"income_cert_validate_documents": "income_cert_validate_documents", END: END},
    )
    graph.add_conditional_edges(
        "income_cert_validate_documents",
        _route_after_validate_documents,
        {"income_cert_generate_draft": "income_cert_generate_draft", END: END},
    )
    graph.add_edge("income_cert_generate_draft", "income_cert_explain_portal")
    graph.add_edge("income_cert_explain_portal", END)

    # ── Caste cert
    graph.add_conditional_edges(
        "caste_cert_check_eligibility",
        _route_after_check_eligibility,
        {"caste_cert_validate_documents": "caste_cert_validate_documents", END: END},
    )
    graph.add_conditional_edges(
        "caste_cert_validate_documents",
        _route_after_validate_documents,
        {"caste_cert_generate_draft": "caste_cert_generate_draft", END: END},
    )
    graph.add_edge("caste_cert_generate_draft", "caste_cert_explain_portal")
    graph.add_edge("caste_cert_explain_portal", END)

    # ── NCL cert
    graph.add_conditional_edges(
        "ncl_cert_check_eligibility",
        _route_after_check_eligibility,
        {"ncl_cert_validate_documents": "ncl_cert_validate_documents", END: END},
    )
    graph.add_conditional_edges(
        "ncl_cert_validate_documents",
        _route_after_validate_documents,
        {"ncl_cert_generate_draft": "ncl_cert_generate_draft", END: END},
    )
    graph.add_edge("ncl_cert_generate_draft", "ncl_cert_explain_portal")
    graph.add_edge("ncl_cert_explain_portal", END)

    # ── Portal guidance → end
    graph.add_edge("guide_portal", END)

    return graph.compile()


# Module-level compiled graph (singleton, thread-safe for async usage)
orchestrator = build_orchestrator()
