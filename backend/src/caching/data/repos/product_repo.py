"""Model, schema, and repo for products - deliberately kept in one file
since the model and schema are trivial and tightly coupled to this repo.
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

import asyncpg
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Model - row-level representation, as stored in Postgres
# ---------------------------------------------------------------------------

CREATE_PRODUCTS_TABLE = """
CREATE TABLE IF NOT EXISTS products (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    cost NUMERIC(12, 2) NOT NULL
);
"""


@dataclass
class ProductModel:
    id: UUID
    name: str
    cost: Decimal

    @classmethod
    def from_record(cls, record: asyncpg.Record) -> "ProductModel":
        return cls(id=record["id"], name=record["name"], cost=record["cost"])


# ---------------------------------------------------------------------------
# Schema - API-facing / cache-facing representation
# ---------------------------------------------------------------------------

class ProductSchema(BaseModel):
    id: UUID
    name: str
    cost: float

    @classmethod
    def from_model(cls, model: ProductModel) -> "ProductSchema":
        return cls(id=model.id, name=model.name, cost=float(model.cost))

    def to_cache_json(self) -> str:
        """Serialize for storing as a Redis string value."""
        return json.dumps({"id": str(self.id), "name": self.name, "cost": self.cost})

    @classmethod
    def from_cache_json(cls, raw: str) -> "ProductSchema":
        data = json.loads(raw)
        return cls(id=UUID(data["id"]), name=data["name"], cost=data["cost"])


class ProductCreateSchema(BaseModel):
    """Request payload for creating/seeding a product (id is generated server-side)."""

    name: str = Field(min_length=1)
    cost: float = Field(gt=0)


class ProductUpdateSchema(BaseModel):
    """Request payload for updating an existing product."""

    name: str = Field(min_length=1)
    cost: float = Field(gt=0)


# ---------------------------------------------------------------------------
# Repo - direct Postgres access via raw asyncpg SQL
# ---------------------------------------------------------------------------

class ProductRepo:
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def create_table(self) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(CREATE_PRODUCTS_TABLE)

    async def insert_product(self, product_id: UUID, name: str, cost: float) -> ProductModel:
        """Insert a new product row. Used for both seeding and the write-through
        / write-behind create paths.
        """
        query = """
            INSERT INTO products (id, name, cost)
            VALUES ($1, $2, $3)
            RETURNING id, name, cost;
        """
        async with self._pool.acquire() as conn:
            record = await conn.fetchrow(query, product_id, name, cost)
        return ProductModel.from_record(record)

    async def get_by_id(self, product_id: UUID) -> ProductModel | None:
        query = "SELECT id, name, cost FROM products WHERE id = $1;"
        async with self._pool.acquire() as conn:
            record = await conn.fetchrow(query, product_id)
        return ProductModel.from_record(record) if record else None

    async def update_product(
        self, product_id: UUID, name: str, cost: float
    ) -> ProductModel | None:
        query = """
            UPDATE products
            SET name = $2, cost = $3
            WHERE id = $1
            RETURNING id, name, cost;
        """
        async with self._pool.acquire() as conn:
            record = await conn.fetchrow(query, product_id, name, cost)
        return ProductModel.from_record(record) if record else None
