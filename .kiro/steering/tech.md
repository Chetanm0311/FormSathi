# FormSathi: Technology

## Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11 (Docker image), FastAPI, Pydantic v2, async SQLAlchemy 2 |
| Database | PostgreSQL 15 (`pgvector/pgvector:pg15` image), asyncpg, Alembic migrations |
| Agents | LangGraph `StateGraph`, LangChain chat models |
| LLM providers | Ollama (default, local), OpenAI, Anthropic (Claude), Amazon Bedrock |
| OCR | PaddleOCR, installed separately via `backend/requirements-ocr.txt` |
| PDF | ReportLab |
| Auth | JWT (python-jose), bcrypt. Roles: `citizen`, `admin` |
| File storage | Pluggable backend: local filesystem (dev) or S3-compatible. The database stores only a reference |
| Frontend | React 18, Vite 5, TypeScript 5, Tailwind CSS 3, Zustand, React Router 6, Axios |
| Tests / lint | pytest with `asyncio_mode = auto`, ruff, `tsc --noEmit` |

## How the pieces are chosen

- **LLM**: every agent calls `get_llm(agent="<name>")` from `app/llm/`. `LLM_PROVIDER` sets the
  default. `AGENT_LLM_OVERRIDES` (JSON) gives an agent its own provider or model. Agent keys are
  `navigation`, `certificate` and `admin_review`. Switching provider is configuration, not code.
  Details are in `llm-providers.md`.
- **Prompts** are Markdown files in `app/prompts/`, loaded by `load_prompt()`. They are not Python strings.
- **Rules** are JSON in `app/knowledge_base/rules/`. Changing a limit is a data change.
- **Government portal**: `GOV_PORTAL_MODE=mock` is the only implemented mode.

## Configuration

Set in `backend/.env` (template: `backend/.env.example`): `APP_ENV`, `SECRET_KEY`, `DATABASE_URL`,
`DATABASE_URL_SYNC`, `LLM_PROVIDER` and the per-provider keys, `AGENT_LLM_OVERRIDES`,
`ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME`, `GOV_PORTAL_MODE`, `STORAGE_BACKEND`,
`MAX_UPLOAD_MB`, `CORS_ORIGINS`, `LOG_LEVEL`. Never commit real secrets.

Frontend: optional `VITE_API_URL` (template: `frontend/.env.example`). Unset means same origin.

## Deployment

- **Frontend** goes on Vercel (`frontend/vercel.json` rewrites `/api/*` to the backend and falls
  back to `index.html` for React Router). Set the Vercel project's Root Directory to `frontend`.
- **Backend** goes on a container host (Render, Railway, Fly.io), not Vercel serverless: PaddleOCR is
  too large and uploads are slow. It needs managed Postgres with the `vector` extension, and
  `alembic upgrade head` before `uvicorn`.
- In production use a hosted LLM (`openai`, `anthropic` or `bedrock`, not `ollama`) and
  `STORAGE_BACKEND=s3`. Local disk is wiped on deploy.

## Common commands

```bash
docker compose up --build              # db (5432) + backend (8000, live reload)
docker exec formsathi_backend alembic upgrade head   # also runs on container start
cd backend && pytest tests/ -q         # backend tests; no database, network or LLM needed
cd frontend && npm run dev             # http://localhost:5173
cd frontend && npm run type-check      # TypeScript check (run before committing UI changes)
```

## Conventions

- Python: type hints, Pydantic v2, async/await. Ruff for lint.
- The `app/validation/` package must not import LangGraph, LangChain or an LLM
  (enforced by `tests/test_validation_boundary.py`).
- Tests stub `BaseAgent._llm_say` to return its fallback and `NavigationAgent._classify_intent` to
  return `APPLY`. If a flow only works with a live model, the flow is wrong.
- New table: add an Alembic migration in `backend/migrations/versions/` and import the model in
  `app/models/__init__.py`.
- Every endpoint needs a JWT except `/api/v1/health` and `/api/v1/auth/*`. Admin routes check the
  role against the database on every request.
- Any mock or simulated government response must be labelled as simulated.
