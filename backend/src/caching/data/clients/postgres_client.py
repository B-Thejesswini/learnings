"""Raw asyncpg connection pool for Postgres.

Deliberately low-level (no ORM) so SQL stays explicit and easy to reason
about when comparing the caching patterns.
"""

import asyncpg

from src.config.settings import get_settings

_pool: asyncpg.Pool | None = None


async def init_pg_pool() -> asyncpg.Pool:
    """Create (once) and return the shared asyncpg connection pool.

    Safe to call multiple times - subsequent calls return the existing pool.
    """
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=1,
            max_size=10,
        )
    return _pool


def get_pg_pool() -> asyncpg.Pool:
    """Return the already-initialized pool.

    Raises:
        RuntimeError: if init_pg_pool() hasn't been awaited yet (e.g. app
            startup/lifespan hasn't run).
    """
    if _pool is None:
        raise RuntimeError(
            "Postgres pool not initialized. Call init_pg_pool() during app startup first."
        )
    return _pool


async def close_pg_pool() -> None:
    """Close the pool and clear the module-level reference."""
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
