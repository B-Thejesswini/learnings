import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.caching.data.clients.postgres_client import close_pg_pool, init_pg_pool
from src.caching.data.clients.redis_client import close_redis_client, init_redis_client
from src.caching.data.repos.product_repo import ProductRepo
from src.caching.routes.product_routes import router as product_router

from loguru import logger

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await init_pg_pool()
    init_redis_client()
    logger.info("client created")
    await ProductRepo(pool).create_table()
    yield
    await close_pg_pool()
    await close_redis_client()


app = FastAPI(title="Caching Patterns Demo", lifespan=lifespan)
app.include_router(product_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
