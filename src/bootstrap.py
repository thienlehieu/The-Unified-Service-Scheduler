"""Application bootstrap — creates infrastructure objects and FastAPI dependencies."""
from __future__ import annotations

from collections.abc import AsyncGenerator

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config import Settings, get_settings

# ---------------------------------------------------------------------------
# Module-level singletons (initialised lazily in bootstrap())
# ---------------------------------------------------------------------------
_engine = None  # type: ignore[assignment]
_session_factory: async_sessionmaker[AsyncSession] | None = None
_redis_client: aioredis.Redis | None = None  # type: ignore[type-arg]


def bootstrap(settings: Settings | None = None) -> None:
    """Initialise shared infrastructure.  Call once at application startup."""
    global _engine, _session_factory, _redis_client

    cfg = settings or get_settings()

    _engine = create_async_engine(
        cfg.database_url,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
        echo=cfg.is_development,
    )

    _session_factory = async_sessionmaker(
        bind=_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    _redis_client = aioredis.from_url(
        cfg.redis_url,
        encoding="utf-8",
        decode_responses=True,
    )


# ---------------------------------------------------------------------------
# FastAPI dependency — yields an AsyncSession per request
# ---------------------------------------------------------------------------

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    if _session_factory is None:
        raise RuntimeError("bootstrap() has not been called")
    async with _session_factory() as session:
        yield session


def get_redis() -> aioredis.Redis:  # type: ignore[type-arg]
    if _redis_client is None:
        raise RuntimeError("bootstrap() has not been called")
    return _redis_client


__all__ = ["bootstrap", "get_db", "get_redis"]
