---
inclusion: auto
name: agent-architecture
description: Activated when working on agents, orchestrator, LangGraph, or multi-agent logic
---

# FormSathi Agent Architecture Guide

## Agent Hierarchy

```
OrchestratorAgent
│   Receives: user message + session state
│   Routes to: certificate-specific agent based on intent
│
├── IncomeCertAgent         (income_cert_agent.py)
├── CasteCertAgent          (caste_cert_agent.py)
├── NonCreamlierAgent       (non_creamiliar_agent.py)
└── NavigationAgent         (navigation_agent.py)
        Guides user to Aaple Sarkar portal
```

## LangGraph State Schema

All agents share a typed state: `FormSathiState` (in `app/agents/state.py`).

```python
class FormSathiState(TypedDict):
    session_id: str
    user_id: str
    messages: list[BaseMessage]
    certificate_type: Optional[CertificateType]   # INCOME | CASTE | NCL
    application_id: Optional[str]
    eligibility_result: Optional[EligibilityResult]
    uploaded_documents: list[DocumentRecord]
    validation_result: Optional[ValidationResult]
    application_draft: Optional[ApplicationDraft]
    current_step: WorkflowStep
    language: Language                             # EN | HI | MR
    user_profile: Optional[UserProfile]
    pending_questions: list[str]
    error: Optional[str]
```

## Orchestrator Routing Rules

1. Parse intent from `messages[-1]`
2. If `certificate_type` is None → call service discovery logic
3. Route to the matched certificate agent
4. If ambiguous → use `NavigationAgent` to clarify

## Certificate Agent Responsibilities

Each certificate agent (`IncomeCertAgent`, `CasteCertAgent`, `NonCreamlierAgent`) follows this internal workflow graph:

```
identify_service → check_eligibility → request_documents
→ extract_documents → validate_documents → generate_draft
→ await_approval → guide_portal
```

## Tool Calling Pattern

Agents use structured tools (via LangGraph `ToolNode`):

- `search_requirements_tool` — fetches from knowledge base
- `evaluate_eligibility_tool` — deterministic rule check
- `extract_document_tool` — OCR + field extraction
- `validate_checklist_tool` — required doc check
- `create_draft_tool` — form field mapping

## Eligibility Rules (DETERMINISTIC — not LLM)

Income Certificate: No income upper limit; must be Maharashtra resident
Caste Certificate: Applicant must belong to recognized caste; supporting lineage docs needed
NCL Certificate: Family income ≤ ₹8 lakh/year AND caste certificate required

These rules are loaded from `app/knowledge_base/rules/` JSON files — never hardcoded in prompts.

## Adding a New Certificate Agent

1. Create `app/agents/<name>_cert_agent.py`
2. Define `<Name>CertAgent` class inheriting `BaseCertAgent`
3. Add rules JSON in `app/knowledge_base/rules/<name>_rules.json`
4. Register in `app/agents/orchestrator.py` routing table
5. Add service record via Alembic migration or seed script
