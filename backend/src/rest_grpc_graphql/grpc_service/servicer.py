"""gRPC servicer for ProductService.

Reuses the same ProductService as REST/GraphQL - only transport and
serialization (protobuf over HTTP/2) differ.
"""

import os
import sys
import time
from uuid import UUID

import grpc

# Generated pb2 modules use flat imports (`import product_pb2 as ...`), so
# the proto/ dir needs to be on sys.path before importing them.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "proto"))
import product_pb2  # noqa: E402
import product_pb2_grpc  # noqa: E402

from src.rest_grpc_graphql.common.perf_logger import log_perf  # noqa: E402
from src.rest_grpc_graphql.data.clients.postgres_client import get_pg_pool  # noqa: E402
from src.rest_grpc_graphql.services.product_service import ProductService  # noqa: E402


class ProductServicer(product_pb2_grpc.ProductServiceServicer):
    async def GetProduct(self, request, context):
        start = time.perf_counter()
        status = "OK"
        response = product_pb2.GetProductResponse()

        try:
            service = ProductService(pool=get_pg_pool())
            product = await service.get_product(UUID(request.product_id))

            if product is None:
                status = "NOT_FOUND"
                await context.abort(grpc.StatusCode.NOT_FOUND, "Product not found")
                return response  # unreachable after abort, kept for clarity

            response = product_pb2.GetProductResponse(
                id=str(product.id),
                name=product.name,
                cost=product.cost,
            )
        except ValueError:
            status = "INVALID_ARGUMENT"
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "product_id must be a valid UUID")
        finally:
            latency_ms = (time.perf_counter() - start) * 1000
            log_perf("GRPC", "GetProduct", latency_ms, response.ByteSize(), status)

        return response
