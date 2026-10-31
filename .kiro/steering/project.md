# FormSathi – Project Steering

## Project Overview

FormSathi is an AI-powered citizen assistant that simplifies Maharashtra government certificate applications (Income, Caste, Non-Creamy Layer) through conversational AI, document intelligence, and multi-agent orchestration.

**Hackathon:** Kiroween 2026 — Category: Frankenstein

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18 + Vite + TypeScript |
| Styling | Tailwind CSS |
| State | Zustand |
| Backend | Python 3.11 + FastAPI |
| AI Orchestration | LangGraph |
| LLM | OpenAI GPT-4o |
| OCR | PaddleOCR |
| Database | PostgreSQL 15 + pgvector |
| File Storage | PostgreSQL references → S3-compatible blob |
| Auth | JWT (python-jose) |
| Migrations | Alembic |

## Repository Layout

```
FormSathi/
├── backend/              # FastAPI application
│   ├── app/
│   │   ├── agents/       # LangGraph multi-agent logic
│   │   ├── api/v1/       # REST endpoint routers
│   │   ├── core/         # Config, security, logging
│   │   ├── db/           # DB engine, session, base
│   │   ├── models/       # SQLAlchemy ORM models
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── services/     # Business logic services
│   │   ├── knowledge_base/ # Government rules & RAG
│   │   └── storage/      # File storage abstraction
│   ├── migrations/       # Alembic migration scripts
│   └── tests/
├── frontend/             # React application
│   ├── src/
│   │   ├── components/   # Shared UI components
│   │   ├── pages/        # Route-level page components
│   │   ├── store/        # Zustand stores
│   │   ├── services/     # API client functions
│   │   ├── types/        # TypeScript type definitions
│   │   └── hooks/        # Custom React hooks
│   └── public/
├── .kiro/                # Kiro IDE configuration
│   ├── steering/         # Steering documents (this folder)
│   ├── specs/            # Feature specifications
│   └── hooks/            # Automation hooks
└── governement_service_required_document_mapping/
```

## Agent Architecture

The system uses a **Hierarchical Multi-Agent** pattern via LangGraph:

```
OrchestratorAgent (routes by certificate type)
├── IncomeCertAgent    (income_cert_agent)
├── CasteCertAgent     (caste_cert_agent)
├── NonCreamlierAgent  (non_creamiliar_agent)
└── NavigationAgent    (navigation_agent — portal guidance)
```

Each certificate agent internally delegates to:
- `EligibilityAgent`
- `DocumentIntelligenceAgent`
- `DocumentValidationAgent`
- `FormAssistantAgent`

## Database Design Principles

- PostgreSQL for all structured data
- `user_documents` table stores **only the storage reference** (URL/path), NOT the raw file bytes
- The storage reference points to S3-compatible blob storage (local MinIO for dev, AWS S3 for prod)
- This makes the storage layer swappable via `app/storage/` abstraction
- pgvector extension for embeddings in the knowledge base

## File Storage Abstraction

```python
# app/storage/base.py — interface
class StorageBackend(ABC):
    async def upload(file, filename) -> str   # returns storage reference
    async def get_signed_url(ref) -> str      # short-lived download URL
    async def delete(ref) -> None
```

- Local dev: `LocalStorageBackend` (filesystem)
- Production: `S3StorageBackend` (AWS S3 / compatible)
- Reference stored in DB as a string like `s3://bucket/path` or `local://uploads/path`

## Coding Standards

- All Python code: type hints, Pydantic v2 models, async/await
- All agent inputs/outputs: typed Pydantic schemas — never raw dicts
- Eligibility evaluation: deterministic Python logic, NOT LLM decisions
- Never hardcode certificate rules in prompts — load from knowledge base
- Every API endpoint: JWT auth required (except `/health` and `/auth/`)
- All mock/simulated government responses: clearly labeled `SIMULATED_*`

## Certificate Services (MVP)

1. **Income Certificate** — 15-day turnaround, Nayab Tahsildar
2. **Caste Certificate** — 45-day turnaround, Sub-Divisional Officer
3. **Non-Creamy Layer Certificate** — 21-day turnaround, Sub Divisional Officer

#[[file:../governement_service_required_document_mapping/income_certificate_requirement.md]]
#[[file:../governement_service_required_document_mapping/caste_certificate_requirement.md]]
#[[file:../governement_service_required_document_mapping/non_creamiliar_requirement.md]]
