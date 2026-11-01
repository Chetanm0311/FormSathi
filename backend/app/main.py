"""FormSathi FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import admin, auth, applications, chat, documents, eligibility, services
from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.services.admin_seed import ensure_admin

setup_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        await ensure_admin()
    except Exception as exc:  # e.g. migrations not applied yet: don't stop the API from starting
        logger.error("Could not create the admin account (have the migrations been run?): %s", exc)
    yield


app = FastAPI(
    lifespan=lifespan,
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
app.include_router(admin.router, prefix=_prefix)


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "service": "FormSathi API"}
