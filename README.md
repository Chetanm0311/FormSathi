# 🪔 FormSathi — AI Government Certificate Assistant

> **Kiroween 2026 Hackathon — Frankenstein Category**

FormSathi is an AI-powered citizen assistant that simplifies Maharashtra government certificate applications through conversational AI, document intelligence, and a multi-agent orchestration system.

**Supported Certificates (MVP)**
| Certificate | Department | Processing Time |
|---|---|---|
| Income Certificate | Revenue Dept | 15 days |
| Caste Certificate | Revenue Dept | 45 days |
| Non-Creamy Layer Certificate | Revenue Dept | 21 days |

---

## Architecture

```
OrchestratorAgent  (LangGraph)
├── IncomeCertAgent       — income_cert_agent.py
├── CasteCertAgent        — caste_cert_agent.py
├── NonCreamlierAgent     — non_creamiliar_agent.py
└── NavigationAgent       — portal guidance + service discovery
```

Each agent uses **deterministic rule evaluation** for eligibility (never LLM guesswork) and loads rules from versioned JSON files in `backend/app/knowledge_base/rules/`.

File storage uses a **pluggable backend**: PostgreSQL stores only a URI reference. Files go to local filesystem in dev and AWS S3 in production — swappable via `STORAGE_BACKEND` env var.

---

## Tech Stack

| Component | Technology |
|---|---|
| Frontend | React 18 + Vite + TypeScript + Tailwind CSS |
| State | Zustand |
| Backend | Python 3.11 + FastAPI |
| AI Orchestration | LangGraph |
| LLM | OpenAI GPT-4o |
| OCR | PaddleOCR |
| Database | PostgreSQL 15 + pgvector |
| File Storage | Local (dev) → AWS S3 (prod) |
| Auth | JWT (python-jose + bcrypt) |
| Migrations | Alembic |

---

## Quick Start (Docker)

```bash
# 1. Clone repo
git clone <repo_url>
cd FormSathi

# 2. Set up environment
cp backend/.env.example backend/.env
# Edit backend/.env and add your OPENAI_API_KEY

# 3. Start everything
docker compose up --build

# Frontend: http://localhost:5173
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

---

## Local Development (without Docker)

### Backend

```bash
cd backend

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your DATABASE_URL and OPENAI_API_KEY

# Run database migrations
alembic upgrade head

# Start dev server
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

### Database (PostgreSQL with pgvector)

```bash
# Using Docker just for the database:
docker run -d \
  --name formsathi_db \
  -e POSTGRES_USER=formsathi \
  -e POSTGRES_PASSWORD=formsathi \
  -e POSTGRES_DB=formsathi \
  -p 5432:5432 \
  pgvector/pgvector:pg15
```

---

## Running Tests

```bash
cd backend
source .venv/bin/activate

# Run all unit tests (no DB or LLM needed)
pytest tests/ -v

# Run specific test file
pytest tests/test_eligibility.py -v
```

---

## Project Structure

```
FormSathi/
├── .kiro/
│   ├── steering/           # Kiro IDE steering documents
│   │   ├── project.md      # Always-included project context
│   │   ├── agents.md       # Auto-included when working on agents
│   │   └── api.md          # Included when editing API files
│   ├── specs/
│   │   └── formsathi-mvp.md  # Full feature specification
│   └── hooks/
│       ├── lint-on-save-backend.json    # Ruff lint on Python save
│       ├── type-check-frontend.json     # TypeScript check on TS save
│       └── agent-coding-standards.json  # Coding standards reminder
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── state.py              # FormSathiState (LangGraph TypedDict)
│   │   │   ├── orchestrator.py       # OrchestratorAgent (main router)
│   │   │   ├── base_cert_agent.py    # Abstract base for cert agents
│   │   │   ├── income_cert_agent.py  # Income Certificate specialist
│   │   │   ├── caste_cert_agent.py   # Caste Certificate specialist
│   │   │   ├── non_creamiliar_agent.py # NCL specialist
│   │   │   └── navigation_agent.py   # Service discovery + portal nav
│   │   ├── api/v1/                   # REST endpoints
│   │   ├── core/                     # Config, security, logging
│   │   ├── db/                       # SQLAlchemy engine + session
│   │   ├── models/                   # ORM models
│   │   ├── schemas/                  # Pydantic v2 schemas
│   │   ├── services/                 # Business logic
│   │   ├── knowledge_base/
│   │   │   └── rules/               # income_rules.json, caste_rules.json, ncl_rules.json
│   │   └── storage/
│   │       ├── base.py              # StorageBackend ABC
│   │       ├── local_storage.py     # Dev: local filesystem
│   │       ├── s3_storage.py        # Prod: AWS S3
│   │       └── factory.py           # Returns configured backend
│   ├── migrations/                   # Alembic migrations
│   └── tests/                        # Unit tests (no LLM needed)
│
├── frontend/
│   └── src/
│       ├── pages/                    # LandingPage, ChatPage, Dashboard, etc.
│       ├── components/               # Shared UI components
│       ├── store/                    # Zustand stores (auth, chat, application)
│       ├── services/                 # API client (axios)
│       └── types/                    # TypeScript types
│
└── governement_service_required_document_mapping/
    ├── income_certificate_requirement.md
    ├── caste_certificate_requirement.md
    └── non_creamiliar_requirement.md
```

---

## Adding a New Certificate Type

The architecture is designed for easy extension:

1. **Create the agent**: `backend/app/agents/<name>_cert_agent.py`
   - Inherit from `BaseCertAgent`
   - Set `service_code = "YOUR_CODE"`
   - Implement `_evaluate_eligibility()`, `_build_document_checklist()`, `_map_form_fields()`

2. **Add the rules**: `backend/app/knowledge_base/rules/<name>_rules.json`
   - Document eligibility rules and required document groups

3. **Register the agent**: Add to `backend/app/agents/orchestrator.py` routing table

4. **Seed the service**: Add to the DB via Alembic migration or seed script

That's it — all chat, document, and application endpoints work automatically.

---

## Security Notes

- File bytes are never stored in PostgreSQL — only URI references
- Short-lived signed URLs for file downloads (900s default)
- JWT authentication on all endpoints except `/health` and `/auth/`
- No government credentials, OTPs, or passwords collected
- All mock/simulated submissions clearly labeled `SIMULATED_*`
- FormSathi is a **preparation assistant**, not the official government portal

---

## Kiro Usage (Hackathon)

This project was built using Kiro IDE with:
- **Spec** (`/.kiro/specs/formsathi-mvp.md`) — structured requirements → design → tasks
- **Steering** (`/.kiro/steering/`) — always-on project context, auto-included agent guide, file-match API standards
- **Hooks** (`/.kiro/hooks/`) — lint on save, TypeScript check on save, coding standards reminder
- **Multi-agent Frankenstein** — LangGraph + OpenAI + PaddleOCR + PostgreSQL/pgvector + deterministic rules engine

---

## Demo Scenario

> "I want an NCL certificate for my college admission."

FormSathi:
1. Identifies Non-Creamy Layer Certificate from the message
2. Checks eligibility: Maharashtra resident? Caste cert? Income ≤ ₹8 lakh?
3. Generates a personalized document checklist (income proof + caste certificate + identity + address)
4. Accepts uploaded documents and runs OCR extraction
5. Validates document completeness
6. Generates an application draft with all form fields
7. User approves → mock "SIMULATED_SUCCESS" submission with reference ID
8. Guides user to the official Aaple Sarkar portal

⚠️ All simulated submissions are clearly labeled and are NOT actual government submissions.
