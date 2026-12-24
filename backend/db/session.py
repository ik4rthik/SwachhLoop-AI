"""
SwachhLoop AI — Database Session
==================================
Sets up the async SQLAlchemy engine and session factory.

Supports:
  - SQLite (aiosqlite)  for local development
  - PostgreSQL (asyncpg) for staging/production

The driver is chosen automatically from DATABASE_URL:
  sqlite+aiosqlite:///./swachhloop.db     → local dev
  postgresql+asyncpg://user:pass@host/db  → production
"""

from typing import Any

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from backend.core.config import settings


# ---------------------------------------------------------------------------
# Async engine
# ---------------------------------------------------------------------------
def engine_options(database_url: str) -> dict[str, Any]:
    """Arguments for create_async_engine() that suit the database in use."""
    url = make_url(database_url)
    options: dict[str, Any] = {"url": url, "pool_pre_ping": True}

    if url.drivername.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    elif url.drivername == "postgresql+asyncpg":
        # asyncpg calls this setting "ssl" and rejects the usual "sslmode".
        ssl_mode = url.query.get("sslmode")
        options["url"] = url.difference_update_query(["sslmode"])
        if ssl_mode is None and (url.host or "").endswith((".supabase.com", ".supabase.co")):
            ssl_mode = "require"
        options["connect_args"] = {"timeout": 20}
        if ssl_mode:
            options["connect_args"]["ssl"] = ssl_mode
        # Supabase's free session pooler allows about 15 connections in total;
        # two instances overlap briefly while a new version is deployed.
        options.update(pool_size=4, max_overflow=2, pool_recycle=300)
    return options


engine = create_async_engine(
    **engine_options(settings.database_url),
    echo=settings.debug,       # Log SQL statements in debug mode
)


# ---------------------------------------------------------------------------
# Session factory
# ---------------------------------------------------------------------------
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,    # Avoid lazy-load errors after commit
    autocommit=False,
    autoflush=False,
)


# ---------------------------------------------------------------------------
# Declarative base — all ORM models will inherit from this
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


# ---------------------------------------------------------------------------
# FastAPI dependency — yields a database session per request
# ---------------------------------------------------------------------------
async def get_db() -> AsyncSession:  # type: ignore[misc]
    """
    Dependency that provides a database session for a single request.

    Usage in a route:
        @router.get("/example")
        async def example(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
