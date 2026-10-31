"""FormSathi FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, applications, chat, documents, eligibility, services
from app.core.config import settings
from app.core.logging import setup_logging

setup_logging()

app = FastAPI(
    title="FormSathi API",
    description=(
        "AI-powered Maharashtra government certificate application assistant. "
        "Supports Income Certificate, Caste Certificate, and Non-Creamy Layer Certificate."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — restrict in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
_prefix = settings.api_prefix
app.include_router(auth.router, prefix=_prefix)
app.include_router(services.router, prefix=_prefix)
app.include_router(chat.router, prefix=_prefix)
app.include_router(eligibility.router, prefix=_prefix)
app.include_router(documents.router, prefix=_prefix)
app.include_router(applications.router, prefix=_prefix)


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "service": "FormSathi API"}
