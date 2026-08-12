from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from src.rest_grpc_graphql.data.clients.postgres_client import get_pg_pool
from src.rest_grpc_graphql.data.repos.product_repo import (
    ProductCreateSchema,
    ProductSchema,
)
from src.rest_grpc_graphql.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


def get_product_service() -> ProductService:
    return ProductService(pool=get_pg_pool(),)


@router.post("/seed", response_model=ProductSchema)
async def seed_product(
    payload: ProductCreateSchema,
    service: ProductService = Depends(get_product_service),
):
    """Insert a product directly into Postgres (no cache involved). Use this
    to seed rows before hitting the pattern-specific endpoints below.
    """
    return await service.seed_product(payload.name, payload.cost)

@router.get("/get-product/{product_id}", response_model=ProductSchema)
async def get_product(
    product_id: UUID,
    service: ProductService = Depends(get_product_service),
):

    product = await service.get_product(product_id)

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    return product

