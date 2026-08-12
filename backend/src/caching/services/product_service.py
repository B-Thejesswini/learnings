"""ProductService: three caching patterns side by side.

- cache-aside:   app checks cache -> miss -> read DB -> populate cache
- write-through: app writes DB and cache together, synchronously, same request
- write-behind:  app writes cache immediately, DB write deferred to a
                  background task (lower write latency, risk of loss if the
                  process dies before the background task runs)
"""

import logging
from uuid import UUID, uuid4

import asyncpg
import redis.asyncio as redis
from fastapi import BackgroundTasks
import time

from src.caching.data.repos.product_repo import ProductRepo, ProductSchema

logger = logging.getLogger(__name__)

_CACHE_KEY_PREFIX = "product:"
_CACHE_TTL_SECONDS = 60


def _cache_key(product_id: UUID) -> str:
    return f"{_CACHE_KEY_PREFIX}{product_id}"


class ProductService:
    def __init__(self, pool: asyncpg.Pool, redis_client: redis.Redis):
        self._repo = ProductRepo(pool)
        self._redis = redis_client

    # ------------------------------------------------------------------
    # Seeding - direct DB insert, bypasses caching entirely
    # ------------------------------------------------------------------

    async def seed_product(self, name: str, cost: float) -> ProductSchema:
        """Insert a product straight into Postgres. Use this to create data
        before exercising cache-aside/write-through/write-behind.
        """
        model = await self._repo.insert_product(uuid4(), name, cost)
        return ProductSchema.from_model(model)

    # ------------------------------------------------------------------
    # Cache-aside
    # ------------------------------------------------------------------

    async def get_product_cache_aside(self, product_id: UUID) -> ProductSchema | None:
        key = _cache_key(product_id)

        cached = await self._redis.get(key)
        if cached is not None:
            logger.info("cache-aside HIT key=%s", key)
            return ProductSchema.from_cache_json(cached)

        logger.info("cache-aside MISS key=%s", key)
        model = await self._repo.get_by_id(product_id)
        if model is None:
            return None

        schema = ProductSchema.from_model(model)
        await self._redis.set(key, schema.to_cache_json(), ex=_CACHE_TTL_SECONDS)
        return schema

    # ------------------------------------------------------------------
    # Write-through
    # ------------------------------------------------------------------

    async def create_product_write_through(self, name: str, cost: float) -> ProductSchema:
        model = await self._repo.insert_product(uuid4(), name, cost)
        schema = ProductSchema.from_model(model)
        await self._redis.set(_cache_key(schema.id), schema.to_cache_json(), ex=_CACHE_TTL_SECONDS)
        return schema

    async def update_product_write_through(
        self, product_id: UUID, name: str, cost: float
    ) -> ProductSchema | None:
        model = await self._repo.update_product(product_id, name, cost)
        if model is None:
            return None
        schema = ProductSchema.from_model(model)
        await self._redis.set(_cache_key(schema.id), schema.to_cache_json(), ex=_CACHE_TTL_SECONDS)
        return schema

    # ------------------------------------------------------------------
    # Write-behind
    # ------------------------------------------------------------------

    async def create_product_write_behind(
        self, name: str, cost: float, background_tasks: BackgroundTasks
    ) -> ProductSchema:
        """Return as soon as the cache is written; the DB insert happens in a
        FastAPI background task after the response is sent. If the process
        crashes before that task runs, this write is lost - that's the
        latency/durability trade-off write-behind makes.
        """
        product_id = uuid4()
        schema = ProductSchema(id=product_id, name=name, cost=cost)
        await self._redis.set(_cache_key(product_id), schema.to_cache_json(), ex=_CACHE_TTL_SECONDS)

        background_tasks.add_task(self._persist_insert, product_id, name, cost)
        return schema

    async def update_product_write_behind(
        self, product_id: UUID, name: str, cost: float, background_tasks: BackgroundTasks
    ) -> ProductSchema:
        schema = ProductSchema(id=product_id, name=name, cost=cost)
        await self._redis.set(_cache_key(product_id), schema.to_cache_json(), ex=_CACHE_TTL_SECONDS)

        background_tasks.add_task(self._persist_update, product_id, name, cost)
        return schema

    async def _persist_insert(self, product_id: UUID, name: str, cost: float) -> None:
        start = time.perf_counter()
        try:
            await self._repo.insert_product(product_id, name, cost)
            logger.info("write-behind: flushed insert id=%s", product_id)
        except Exception:
            logger.exception("write-behind: failed to flush insert id=%s", product_id)
        end = time.perf_counter()

        logger.info(
            f"Background DB insert completed in "
            f"{end - start:.6f}s"
        )

    async def _persist_update(self, product_id: UUID, name: str, cost: float) -> None:
        try:
            await self._repo.update_product(product_id, name, cost)
            logger.info("write-behind: flushed update id=%s", product_id)
        except Exception:
            logger.exception("write-behind: failed to flush update id=%s", product_id)
