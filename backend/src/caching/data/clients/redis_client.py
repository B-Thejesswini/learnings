"""Async Redis client, configured from settings.py."""

import redis.asyncio as redis

from src.config.settings import get_settings

_client: redis.Redis | None = None


def init_redis_client() -> redis.Redis:
    """Create (once) and return the shared Redis client.

    Safe to call multiple times - subsequent calls return the existing client.
    Connection is lazy: redis-py doesn't actually connect until the first command.
    """
    global _client
    if _client is None:
        settings = get_settings()
        _client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            password=settings.redis_password,
            decode_responses=True,
        )
    return _client


def get_redis_client() -> redis.Redis:
    """Return the already-initialized Redis client.

    Raises:
        RuntimeError: if init_redis_client() hasn't been called yet (e.g. app
            startup/lifespan hasn't run).
    """
    if _client is None:
        raise RuntimeError(
            "Redis client not initialized. Call init_redis_client() during app startup first."
        )
    return _client


async def close_redis_client() -> None:
    """Close the client and clear the module-level reference."""
    global _client
    if _client is not None:
        await _client.close()
        _client = None
