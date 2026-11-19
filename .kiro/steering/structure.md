# FormSathi: Project structure

```
FormSathi/
├── backend/
│   ├── app/
│   │   ├── main.py                  FastAPI app, CORS, router registration
│   │   ├── agents/
│   │   │   ├── base.py              BaseAgent: lazy LLM, role prompt, _llm_say(...) with fallback
│   │   │   ├── state.py             FormSathiState (LangGraph TypedDict)
│   │   │   ├── orchestrator/        graph.py: the StateGraph and its routers
│   │   │   ├── navigation_agent/    service discovery, APPLY vs QUESTION, portal guidance
│   │   │   ├── certificate_agent/   one class for Income, Caste and NCL
│   │   │   ├── document_verification_agent/   OCR -> identity verdict -> message
│   │   │   ├── admin_review_agent/  advisory review for the officer
│   │   │   └── chat_assistant/      conversation.py: sessions + HTTP/graph bridge
│   │   ├── validation/              deterministic decisions, no LLM imports
│   │   │   ├── rules.py, eligibility.py, checklist.py, form_mapping.py
│   │   │   ├── identity.py, admin_checks.py, service_detection.py
│   │   │   └── chat_input.py        answer parsers and en/hi/mr message tables
│   │   ├── llm/                     provider registry; providers/ has ollama, openai, anthropic, bedrock
│   │   ├── prompts/                 <agent>/role.md, chat_assistant/tasks/, shared/guardrails.md
│   │   ├── knowledge_base/rules/    income_rules.json, caste_rules.json, ncl_rules.json
│   │   ├── api/v1/                  routers: auth, services, chat, eligibility, documents,
│   │   │                            applications, admin, plus dependencies.py (auth guards)
│   │   ├── models/                  SQLAlchemy ORM (user, document, application, service, chat_session)
│   │   ├── schemas/                 Pydantic request/response models
│   │   ├── services/                application, document (OCR), certificate (PDF), review,
│   │   │                            chat_session_store, admin_seed
│   │   ├── storage/                 StorageBackend interface + local / S3 implementations
│   │   ├── core/                    config (pydantic-settings), security (JWT), logging
│   │   └── db/                      engine, session, Base
│   ├── migrations/versions/         0001 initial, 0002 admin review, 0003 chat sessions
│   ├── tests/
│   └── uploads/                     local file storage (dev only)
├── frontend/src/
│   ├── pages/                       Landing, Login, Chat, Dashboard, ApplicationWorkspace,
│   │                                DocumentCenter, Admin* (queue, detail, agent info)
│   ├── components/                  Layout/, admin/, ErrorBoundary
│   ├── store/                       Zustand: authStore, chatStore
│   ├── services/                    axios client and per-area API functions
│   └── types/                       shared TypeScript types
├── .kiro/                           specs/, steering/, hooks/
├── governement_service_required_document_mapping/   source requirement notes per certificate
├── docker-compose.yml
└── idea.md, ARCHITECTURE.md, README.md
```

## Where things go

| If you are adding... | Put it in |
|---|---|
| An eligibility, checklist or form rule | `knowledge_base/rules/*.json` (data), or `validation/` (logic) |
| A decision that must be reproducible | `validation/`, never in an agent or a prompt |
| LLM wording or understanding | An agent in `agents/`, with a scripted fallback |
| An agent's persona | `prompts/<agent_name>/role.md` |
| A new certificate | A rules JSON and a DB seed. No new agent class |
| A new LLM provider | `llm/providers/<name>_provider.py`, imported in `providers/__init__.py` |
| A new endpoint | `api/v1/<area>.py`, schemas in `schemas/`, logic in `services/` |
| A new table | A model in `models/` and an Alembic migration |
| A new screen | `frontend/src/pages/`, with API calls in `services/` and shared state in `store/` |

## Naming

- Agent nodes: `node_<action>`. LangGraph node names: `<service>_<action>`, e.g. `income_cert_check_eligibility`.
- Workflow steps and chat stages are enums or constants (`WorkflowStep`, `STAGE_*`). Don't use bare strings.
- Rule file names: `<name>_rules.json`. Prompt files: Markdown, no code strings.
