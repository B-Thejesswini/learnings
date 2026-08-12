"""GraphQL layer (Strawberry), mirroring the REST get-product endpoint.

Mounted at /graphql in main.py. Reuses ProductService so business logic
(and Postgres access) is identical to REST/gRPC - only the transport and
serialization differ, which is the point of this comparison project.
"""

import time
from uuid import UUID

import strawberry
from strawberry.extensions import SchemaExtension
from strawberry.fastapi import GraphQLRouter

from src.rest_grpc_graphql.common.perf_logger import log_perf
from src.rest_grpc_graphql.data.clients.postgres_client import get_pg_pool
from src.rest_grpc_graphql.services.product_service import ProductService


# ---------------------------------------------------------------------------
# Perf-logging extension - wraps each GraphQL operation execution, timing it
# and measuring the serialized JSON size of the result. This is
# resolver/operation-level detail, distinct from the transport-level REST
# middleware log line in main.py.
# ---------------------------------------------------------------------------

class PerfLoggingExtension(SchemaExtension):
    def on_execute(self):
        self._start = time.perf_counter()
        yield
        latency_ms = (time.perf_counter() - self._start) * 1000

        result = self.execution_context.result
        operation_name = self.execution_context.operation_name or "anonymous_operation"

        payload_bytes = 0
        status = "ok"
        if result is not None:
            import json

            data = getattr(result, "data", None)
            errors = getattr(result, "errors", None)
            if data is not None:
                payload_bytes = len(json.dumps(data).encode("utf-8"))
            if errors:
                status = "error"

        log_perf("GRAPHQL", operation_name, latency_ms, payload_bytes, status)


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

@strawberry.type
class Product:
    id: strawberry.ID
    name: str
    cost: float


def _get_product_service() -> ProductService:
    return ProductService(pool=get_pg_pool())


@strawberry.type
class Query:
    @strawberry.field(description="Fetch a single product by id (mirrors REST GET /products/get-product/{id})")
    async def get_product(self, product_id: strawberry.ID) -> Product | None:
        service = _get_product_service()
        product = await service.get_product(UUID(str(product_id)))
        if product is None:
            return None
        return Product(id=strawberry.ID(str(product.id)), name=product.name, cost=product.cost)


schema = strawberry.Schema(query=Query, extensions=[PerfLoggingExtension])

# graphql_router is included in main.py with prefix="/graphql".
# GraphiQL (interactive browser UI) is enabled by default at that same path
# since Swagger cannot exercise GraphQL/gRPC - use it for manual testing:
#   http://localhost:8000/graphql
graphql_router = GraphQLRouter(schema)
