"""FormSathi Orchestrator — LangGraph multi-agent coordinator.

Routing logic:
  1. If certificate_type is UNKNOWN → NavigationAgent.identify_service
  2. Once service is identified → route to the matching CertAgent workflow
  3. NavigationAgent.guide_portal when draft is approved

Each certificate agent handles its own workflow sub-graph.
"""

from langgraph.graph import END, StateGraph

from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.navigation_agent import NavigationAgent
from app.agents.non_creamiliar_agent import NonCreamlierAgent
from app.agents.state import CertificateType, FormSathiState, WorkflowStep

# ── Agent instances ────────────────────────────────────────────────────────────

_nav = NavigationAgent()
_income = IncomeCertAgent()
_caste = CasteCertAgent()
_ncl = NonCreamlierAgent()

# ── Router functions ────────────────────────────────────────────────────────────


def _route_after_identify(state: FormSathiState) -> str:
    cert_type = state.get("certificate_type", CertificateType.UNKNOWN.value)
    step = state.get("current_step", WorkflowStep.GREETING.value)

    if cert_type == CertificateType.UNKNOWN.value:
        return "identify_service"  # stay in navigation

    if step in (WorkflowStep.SERVICE_IDENTIFIED.value, WorkflowStep.GREETING.value):
        return f"{cert_type.lower()}_check_eligibility"

    if step == WorkflowStep.ELIGIBILITY_ASSESSED.value:
        return f"{cert_type.lower()}_validate_documents"

    if step == WorkflowStep.DOCUMENTS_VALIDATED.value:
        return f"{cert_type.lower()}_generate_draft"

    if step == WorkflowStep.DRAFT_READY.value:
        return "guide_portal"

    if step in (WorkflowStep.READY_FOR_PORTAL.value, WorkflowStep.COMPLETE.value):
        return END

    return "identify_service"


# ── Graph construction ──────────────────────────────────────────────────────────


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

    # ── Conditional routing from identify_service
    graph.add_conditional_edges(
        "identify_service",
        _route_after_identify,
        {
            "identify_service": "identify_service",
            "income_cert_check_eligibility": "income_cert_check_eligibility",
            "caste_cert_check_eligibility": "caste_cert_check_eligibility",
            "ncl_cert_check_eligibility": "ncl_cert_check_eligibility",
            "guide_portal": "guide_portal",
            END: END,
        },
    )

    # ── Income cert linear flow
    graph.add_edge("income_cert_check_eligibility", "income_cert_validate_documents")
    graph.add_edge("income_cert_validate_documents", "income_cert_generate_draft")
    graph.add_edge("income_cert_generate_draft", "income_cert_explain_portal")
    graph.add_edge("income_cert_explain_portal", END)

    # ── Caste cert linear flow
    graph.add_edge("caste_cert_check_eligibility", "caste_cert_validate_documents")
    graph.add_edge("caste_cert_validate_documents", "caste_cert_generate_draft")
    graph.add_edge("caste_cert_generate_draft", "caste_cert_explain_portal")
    graph.add_edge("caste_cert_explain_portal", END)

    # ── NCL cert linear flow
    graph.add_edge("ncl_cert_check_eligibility", "ncl_cert_validate_documents")
    graph.add_edge("ncl_cert_validate_documents", "ncl_cert_generate_draft")
    graph.add_edge("ncl_cert_generate_draft", "ncl_cert_explain_portal")
    graph.add_edge("ncl_cert_explain_portal", END)

    # ── Portal guidance → end
    graph.add_edge("guide_portal", END)

    return graph.compile()


# Module-level compiled graph (cached)
orchestrator = build_orchestrator()
