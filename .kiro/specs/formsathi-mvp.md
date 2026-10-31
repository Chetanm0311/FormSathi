# FormSathi MVP Specification

## Overview

FormSathi is an AI-powered assistant for Maharashtra government certificate applications. The MVP supports three Revenue Department certificates: Income Certificate, Caste Certificate, and Non-Creamy Layer Certificate.

## Requirements

### REQ-001: Multi-Agent Orchestration
The system shall use a LangGraph-based OrchestratorAgent that routes user requests to specialized certificate agents (IncomeCertAgent, CasteCertAgent, NonCreamlierAgent) and a NavigationAgent.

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
Each certificate service shall be self-contained. Adding a new certificate type requires only: a new agent file, a rules JSON, and a DB seed record — no changes to core orchestration.

### REQ-009: Knowledge Base with RAG
Government service requirements shall be stored in PostgreSQL with pgvector embeddings for semantic retrieval, with source metadata (URL, publication date, verification date).

### REQ-010: Security
All document access shall require user-level authorization. Downloads shall use short-lived signed URLs. No passwords or OTPs shall be collected.

## Design

### Backend Structure

```
backend/app/
├── agents/
│   ├── state.py                # FormSathiState TypedDict
│   ├── orchestrator.py         # OrchestratorAgent (LangGraph)
│   ├── base_cert_agent.py      # Abstract base for cert agents
│   ├── income_cert_agent.py    # Income certificate specialist
│   ├── caste_cert_agent.py     # Caste certificate specialist
│   ├── non_creamiliar_agent.py # NCL certificate specialist
│   ├── navigation_agent.py     # Portal navigation guidance
│   └── tools/                  # LangGraph tool definitions
│       ├── knowledge_tools.py
│       ├── eligibility_tools.py
│       ├── document_tools.py
│       └── application_tools.py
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
