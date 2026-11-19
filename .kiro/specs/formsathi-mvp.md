# FormSathi MVP Specification

## Overview

FormSathi is an AI-powered assistant for Maharashtra government certificate applications. The MVP supports three Revenue Department certificates: Income Certificate, Caste Certificate, and Non-Creamy Layer Certificate.

## Requirements

### REQ-001: Multi-Agent Orchestration
The system shall use a LangGraph orchestrator (`app/agents/orchestrator/graph.py`) that routes user requests between a NavigationAgent (service discovery, APPLY vs QUESTION intent, portal guidance), a CertificateAgent (one class serving Income, Caste and NCL), a DocumentVerificationAgent and an AdminReviewAgent. Every agent extends `BaseAgent`, loads its role from `app/prompts/<agent>/role.md`, and falls back to scripted text when the LLM is unavailable.

### REQ-001a: Pluggable LLM
Each agent shall obtain its model through `get_llm(agent=...)`. Ollama, OpenAI, Anthropic and Amazon Bedrock shall be selectable by configuration (`LLM_PROVIDER`, `AGENT_LLM_OVERRIDES`) with no code change.

### REQ-001b: Review and issue
A submitted application shall be reviewed by an admin, assisted by an advisory AI review (deterministic checks plus an LLM summary). On approval a certificate number is issued and the applicant can download the certificate PDF. On rejection the applicant sees the reason.

### REQ-002: Conversational Interface
The system shall provide a chat interface that supports English, Hindi, and Marathi queries.

### REQ-003: Eligibility Evaluation
The system shall evaluate eligibility using deterministic rule-based logic loaded from versioned JSON rule files — not LLM inference.

### REQ-004: Document Upload and OCR
The system shall accept PDF, JPG, JPEG, and PNG uploads, extract text and structured fields via OCR (PaddleOCR), and return extraction results with confidence scores.

### REQ-005: File Storage Abstraction
The system shall store only a storage reference string in PostgreSQL. File bytes go to a pluggable storage backend (local filesystem in dev, S3-compatible in prod).

### REQ-006: Application Lifecycle
The system shall maintain application state through: INITIATED → SERVICE_IDENTIFIED → ELIGIBILITY_ASSESSED → DOCUMENTS_UPLOADED → DOCUMENTS_VALIDATED → DRAFT_READY → AWAITING_USER_APPROVAL → READY_FOR_OFFICIAL_PORTAL → SUBMISSION_SIMULATED.

### REQ-007: Mock Government Submission
The system shall provide a mock government portal adapter that returns clearly labeled SIMULATED responses. Real government API submission is a future integration.

### REQ-008: Modular Certificate Services
Adding a new certificate type shall require only a rules JSON and a DB seed record. The CertificateAgent is data-driven, so no new agent class is needed.

### REQ-009: Knowledge Base with RAG
Government service requirements shall be stored in PostgreSQL with pgvector embeddings for semantic retrieval, with source metadata (URL, publication date, verification date).

### REQ-010: Security
All document access shall require user-level authorization. Downloads shall use short-lived signed URLs. No passwords or OTPs shall be collected.

## Design

### Backend Structure

```
backend/app/
├── agents/
│   ├── base.py                       # BaseAgent: lazy LLM, role prompt, _llm_say with fallback
│   ├── state.py                      # FormSathiState TypedDict
│   ├── orchestrator/graph.py         # LangGraph StateGraph
│   ├── navigation_agent/             # discovery, intent, portal guidance
│   ├── certificate_agent/            # Income, Caste, NCL (data-driven)
│   ├── document_verification_agent/  # OCR + identity verdict
│   ├── admin_review_agent/           # advisory review for the officer
│   └── chat_assistant/conversation.py  # sessions + HTTP/graph bridge
├── llm/                              # provider registry (ollama, openai, anthropic, bedrock)
├── prompts/                          # role.md per agent, shared guardrails
├── validation/                       # deterministic validators (no LLM)
├── api/v1/
│   ├── auth.py
│   ├── services.py
│   ├── chat.py
│   ├── documents.py
│   ├── applications.py
│   └── eligibility.py
├── core/
│   ├── config.py               # Settings via pydantic-settings
│   ├── security.py             # JWT utilities
│   └── logging.py
├── db/
│   ├── base.py
│   ├── session.py
│   └── init_db.py
├── models/                     # SQLAlchemy ORM models
├── schemas/                    # Pydantic v2 schemas
├── services/                   # Business logic
├── knowledge_base/
│   ├── rules/                  # JSON eligibility rules
│   │   ├── income_rules.json
│   │   ├── caste_rules.json
│   │   └── ncl_rules.json
│   └── embeddings.py           # pgvector RAG utilities
└── storage/
    ├── base.py                 # StorageBackend ABC
    ├── local_storage.py        # LocalStorageBackend
    └── s3_storage.py           # S3StorageBackend
```

### Frontend Structure

```
frontend/src/
├── components/
│   ├── Chat/                   # ChatInterface, MessageBubble
│   ├── Documents/              # DocumentUpload, DocumentCard
│   ├── Applications/           # ApplicationCard, StatusBadge
│   └── Layout/                 # Navbar, Sidebar
├── pages/
│   ├── LandingPage.tsx
│   ├── DashboardPage.tsx
│   ├── ChatPage.tsx
│   ├── DocumentCenterPage.tsx
│   └── ApplicationWorkspacePage.tsx
├── store/
│   ├── authStore.ts
│   ├── chatStore.ts
│   └── applicationStore.ts
├── services/
│   ├── api.ts                  # Axios client
│   ├── chatService.ts
│   └── documentService.ts
└── types/
    └── index.ts
```

## Tasks

- [ ] TASK-001: Initialize backend (FastAPI + PostgreSQL + Alembic)
- [ ] TASK-002: Create all SQLAlchemy models and Alembic migrations
- [ ] TASK-003: Implement JWT auth (register, login)
- [ ] TASK-004: Implement storage abstraction (local + S3 interface)
- [ ] TASK-005: Implement FormSathiState and OrchestratorAgent
- [ ] TASK-006: Implement IncomeCertAgent with eligibility rules
- [ ] TASK-007: Implement CasteCertAgent with eligibility rules
- [ ] TASK-008: Implement NonCreamlierAgent with eligibility rules
- [ ] TASK-009: Implement NavigationAgent
- [ ] TASK-010: Implement document upload, OCR extraction, validation endpoints
- [ ] TASK-011: Implement application lifecycle management
- [ ] TASK-012: Implement mock government portal adapter
- [ ] TASK-013: Seed knowledge base with official requirements
- [ ] TASK-014: Initialize React frontend with routing and Zustand
- [ ] TASK-015: Build Chat, Dashboard, Document Center pages
- [ ] TASK-016: Build Application Workspace page
- [ ] TASK-017: Docker Compose setup for local development
