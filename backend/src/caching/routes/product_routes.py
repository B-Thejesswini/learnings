from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from src.caching.data.clients.postgres_client import get_pg_pool
from src.caching.data.clients.redis_client import get_redis_client
from src.caching.data.repos.product_repo import (
    ProductCreateSchema,
    ProductSchema,
    ProductUpdateSchema,
)
from src.caching.services.product_service import ProductService
from loguru import logger
from datetime import datetime, timezone

router = APIRouter(prefix="/products", tags=["products"])


def get_product_service() -> ProductService:
    return ProductService(pool=get_pg_pool(), redis_client=get_redis_client())


@router.post("/seed", response_model=ProductSchema)
async def seed_product(
    payload: ProductCreateSchema,
    service: ProductService = Depends(get_product_service),
):
    """Insert a product directly into Postgres (no cache involved). Use this
    to seed rows before hitting the pattern-specific endpoints below.
    """
    return await service.seed_product(payload.name, payload.cost)

# ---------------------------------------------------------------------------
# Cache-aside
# ---------------------------------------------------------------------------

@router.get("/cache-aside/{product_id}", response_model=ProductSchema)
async def get_product_cache_aside(
    product_id: UUID,
    service: ProductService = Depends(get_product_service),
):
    start = datetime.now(timezone.utc)
    logger.info(f"[{start.isoformat()}] CACHE-ASIDE request started")

    product = await service.get_product_cache_aside(product_id)

    end = datetime.now(timezone.utc)
    logger.info(
        f"[{end.isoformat()}] CACHE-ASIDE response returned "
        f"(duration={(end - start).total_seconds():.3f}s)"
    )

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    return product


# ---------------------------------------------------------------------------
# Write-through
# ---------------------------------------------------------------------------

@router.post("/write-through", response_model=ProductSchema)
async def create_product_write_through(
    payload: ProductCreateSchema,
    service: ProductService = Depends(get_product_service),
):
    start = datetime.now(timezone.utc)
    logger.info(f"[{start.isoformat()}] WRITE-THROUGH CREATE started")

    product = await service.create_product_write_through(
        payload.name,
        payload.cost,
    )

    end = datetime.now(timezone.utc)
    logger.info(
        f"[{end.isoformat()}] WRITE-THROUGH CREATE response returned "
        f"(duration={(end - start).total_seconds():.3f}s)"
    )

    return product


@router.put("/write-through/{product_id}", response_model=ProductSchema)
async def update_product_write_through(
    product_id: UUID,
    payload: ProductUpdateSchema,
    service: ProductService = Depends(get_product_service),
):
    start = datetime.now(timezone.utc)
    logger.info(f"[{start.isoformat()}] WRITE-THROUGH UPDATE started")

    product = await service.update_product_write_through(
        product_id,
        payload.name,
        payload.cost,
    )

    end = datetime.now(timezone.utc)
    logger.info(
        f"[{end.isoformat()}] WRITE-THROUGH UPDATE response returned "
        f"(duration={(end - start).total_seconds():.3f}s)"
    )

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    return product


# ---------------------------------------------------------------------------
# Write-behind
# ---------------------------------------------------------------------------

@router.post("/write-behind", response_model=ProductSchema)
async def create_product_write_behind(
    payload: ProductCreateSchema,
    background_tasks: BackgroundTasks,
    service: ProductService = Depends(get_product_service),
):
    """
    Responds as soon as the cache write completes.
    The DB insert runs afterwards in a background task.
    """

    start = datetime.now(timezone.utc)
    logger.info(f"[{start.isoformat()}] WRITE-BEHIND CREATE started")

    product = await service.create_product_write_behind(
        payload.name,
        payload.cost,
        background_tasks,
    )

    end = datetime.now(timezone.utc)
    logger.info(
        f"[{end.isoformat()}] WRITE-BEHIND CREATE response returned "
        f"(duration={(end - start).total_seconds():.3f}s)"
    )

    return product

@router.put("/write-behind/{product_id}", response_model=ProductSchema)
async def update_product_write_behind(
    product_id: UUID,
    payload: ProductUpdateSchema,
    background_tasks: BackgroundTasks,
    service: ProductService = Depends(get_product_service),
):
    return await service.update_product_write_behind(
        product_id, payload.name, payload.cost, background_tasks
    )
