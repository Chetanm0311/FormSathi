---
inclusion: auto
name: agent-architecture
description: Activated when working on agents, orchestrator, LangGraph, prompts, or the chat flow
---

# FormSathi Agent Architecture

## The rule

**Agents write words and understand language. Validators make decisions.**

- `app/validation/` is deterministic: eligibility, document checklist, form mapping, identity
  check, admin checks. It never imports LangGraph, LangChain or an LLM.
- `app/agents/` calls validators, then asks an LLM to explain the result. Every LLM call has a
  scripted fallback, so the journey still works when no model is reachable.
- Understanding what the user means (intent, free text) is LLM work. Deciding whether they are
  eligible or whether a document is missing is validator work.

## Layout

```
app/agents/
├── base.py                      BaseAgent: lazy llm, role prompt, _llm_say(task, context, fallback)
├── state.py                     FormSathiState (LangGraph TypedDict)
├── navigation_agent/            service discovery, APPLY vs QUESTION intent, portal guidance
├── certificate_agent/           one class for Income, Caste, NCL (data differs, code does not)
├── document_verification_agent/ OCR -> identity verdict -> message (no LLM, name stays local)
├── admin_review_agent/          deterministic checks + LLM summary for the officer
├── orchestrator/graph.py        LangGraph StateGraph wiring the nodes
└── chat_assistant/conversation.py   session store + bridge between HTTP and the graph
app/prompts/<agent>/role.md      each agent's identity, as a Markdown file
```

## Orchestrator flow

```
identify_service -> check_eligibility -> validate_documents -> generate_draft -> explain_portal
                          |                    |
                  END unless POTENTIALLY   END until the checklist is complete
                  _ELIGIBLE
```

The graph pauses (reaches END) whenever it needs the user, and the next message resumes from
`current_step`. Do not add unconditional edges between certificate nodes.

## End-to-end journey

chat -> eligibility -> documents (OCR + name check) -> draft -> user submits ->
admin queue -> admin review agent (advisory) -> admin approves or rejects ->
certificate number issued -> `GET /applications/{id}/certificate` returns the PDF to the owner.

## Adding an agent

1. Subclass `BaseAgent`, set `agent_name` (also the `AGENT_LLM_OVERRIDES` key) and `temperature`.
2. Add `app/prompts/<agent_name>/role.md`.
3. Use `_llm_say(task=..., context=..., fallback=...)`. Never put names, addresses, income or
   ID numbers in `context`.
4. Register nodes in `orchestrator/graph.py` with conditional edges.

## Adding a certificate

Add `app/knowledge_base/rules/<name>_rules.json` and a DB seed record. No new agent class.

## Tests

Tests stub `BaseAgent._llm_say` to return its fallback and `NavigationAgent._classify_intent`
to return `APPLY`. If a flow breaks with the LLM off, the flow is wrong.
