"""Manual test client for the gRPC ProductService.

Usage (from the project root, with grpc_service/server.py already running):

    python -m src.rest_grpc_graphql.grpc_service.client <product_id>

Prints the response and round-trip latency observed from the client side
(compare against the server-side [GRPC] log line for the same call - the
gap between the two is network + serialization overhead).
"""

import asyncio
import os
import sys
import time

import grpc

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "proto"))
import product_pb2  # noqa: E402
import product_pb2_grpc  # noqa: E402

GRPC_PORT = os.environ.get("GRPC_PORT", "50051")


async def get_product(product_id: str) -> None:
    async with grpc.aio.insecure_channel(f"localhost:{GRPC_PORT}") as channel:
        stub = product_pb2_grpc.ProductServiceStub(channel)
        request = product_pb2.GetProductRequest(product_id=product_id)

        start = time.perf_counter()
        try:
            response = await stub.GetProduct(request)
        except grpc.aio.AioRpcError as e:
            latency_ms = (time.perf_counter() - start) * 1000
            print(f"RPC failed: {e.code()} - {e.details()} (client_latency_ms={latency_ms:.2f})")
            return

        latency_ms = (time.perf_counter() - start) * 1000
        print(f"id={response.id} name={response.name} cost={response.cost}")
        print(f"client_latency_ms={latency_ms:.2f} response_bytes={response.ByteSize()}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m src.rest_grpc_graphql.grpc_service.client <product_id>")
        sys.exit(1)

    asyncio.run(get_product(sys.argv[1]))
