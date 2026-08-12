"""Standalone gRPC server for ProductService.

Run this alongside your existing FastAPI/uvicorn process (REST + GraphQL).
It needs its own Postgres pool since it's a separate process.

Usage (from the project root, same place you run uvicorn from):

    python -m src.rest_grpc_graphql.grpc_service.server

Listens on 0.0.0.0:50051 by default (override with GRPC_PORT env var).
Test it with grpc_service/client.py.
"""

import asyncio
import os
import sys

import grpc
from loguru import logger

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "proto"))
import product_pb2_grpc  # noqa: E402

from src.rest_grpc_graphql.data.clients.postgres_client import close_pg_pool, init_pg_pool  # noqa: E402
from src.rest_grpc_graphql.grpc_service.servicer import ProductServicer  # noqa: E402

GRPC_PORT = os.environ.get("GRPC_PORT", "50051")


async def serve() -> None:
    await init_pg_pool()
    logger.info("[GRPC] postgres pool initialized")

    server = grpc.aio.server()
    product_pb2_grpc.add_ProductServiceServicer_to_server(ProductServicer(), server)

    listen_addr = f"0.0.0.0:{GRPC_PORT}"
    server.add_insecure_port(listen_addr)

    logger.info(f"[GRPC] server starting on {listen_addr}")
    await server.start()

    try:
        await server.wait_for_termination()
    finally:
        logger.info("[GRPC] shutting down")
        await server.stop(grace=2)
        await close_pg_pool()


if __name__ == "__main__":
    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass
