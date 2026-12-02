"""Async database session factory."""

import os

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings

# Serverless (Vercel): each invocation may run in a fresh container, so don't keep a
# connection pool. Use the database provider's pooled connection string instead.
_engine_kwargs: dict = (
    {"poolclass": NullPool} if os.getenv("VERCEL") else {"pool_pre_ping": True}
)

engine = create_async_engine(
    settings.database_url,
    echo=(settings.app_env == "development"),
    **_engine_kwargs,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:  # type: ignore[misc]
    """FastAPI dependency for a database session."""
    async with AsyncSessionLocal() as session:
        yield session
