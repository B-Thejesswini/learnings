from loguru import logger
from uuid import UUID, uuid4

import asyncpg

from src.rest_grpc_graphql.data.repos.product_repo import ProductRepo, ProductSchema

class ProductService:
    def __init__(self, pool: asyncpg.Pool):
        self._repo = ProductRepo(pool)
        

    # ------------------------------------------------------------------
    # Seeding - direct DB insert, bypasses caching entirely
    # ------------------------------------------------------------------

    async def seed_product(self, name: str, cost: float) -> ProductSchema:
        """Insert a product straight into Postgres. Use this to create data
        before exercising cache-aside/write-through/write-behind.
        """
        model = await self._repo.insert_product(uuid4(), name, cost)
        return ProductSchema.from_model(model)


    async def get_product(self, product_id: UUID) -> ProductSchema | None:
    
        logger.info(f"getting product {product_id}")
        model = await self._repo.get_by_id(product_id)
        if model is None:
            return None

        schema = ProductSchema.from_model(model)
        return schema
