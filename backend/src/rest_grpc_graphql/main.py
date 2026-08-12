import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from starlette.responses import Response

from src.rest_grpc_graphql.data.clients.postgres_client import close_pg_pool, init_pg_pool

from src.rest_grpc_graphql.routes.product_routes import router as product_router
from src.rest_grpc_graphql.graphql.schema import graphql_router
from src.rest_grpc_graphql.common.perf_logger import log_perf

from loguru import logger

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await init_pg_pool()
    logger.info("starting postgres pool")
    #await ProductRepo(pool).create_table()
    yield
    await close_pg_pool()


app = FastAPI(title="REST vs gRPC vs graphQL Demo", lifespan=lifespan)


@app.middleware("http")
async def perf_logging_middleware(request: Request, call_next):
    """Times every HTTP request and logs response payload size.

    Buffers the response body to measure its byte length, then reassembles
    an identical response so downstream behavior (Swagger, clients) is
    unaffected. GraphQL requests (POST /graphql) pass through here too, but
    are logged again with operation-level detail by the Strawberry
    extension in graphql/schema.py - the two log lines are complementary,
    not duplicates (transport-level vs resolver-level).
    """
    start = time.perf_counter()
    response = await call_next(request)

    body = b""
    async for chunk in response.body_iterator:
        body += chunk

    latency_ms = (time.perf_counter() - start) * 1000
    operation = f"{request.method} {request.url.path}"
    log_perf("REST", operation, latency_ms, len(body), status=str(response.status_code))

    # Drop content-length/content-type from the original headers - Response
    # recomputes both from `content`/`media_type`, so keeping the stale ones
    # around risks duplicate or mismatched headers.
    passthrough_headers = {
        k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-type")
    }

    return Response(
        content=body,
        status_code=response.status_code,
        headers=passthrough_headers,
        media_type=response.media_type,
    )


app.include_router(product_router)
app.include_router(graphql_router, prefix="/graphql")


@app.get("/health")
async def health():
    return {"status": "ok"}
