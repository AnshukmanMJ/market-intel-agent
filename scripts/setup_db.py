"""Initialize PostgreSQL schema with pgvector extension."""
from __future__ import annotations

import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src.config import settings

DDL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS research_embeddings (
    id UUID PRIMARY KEY,
    company_name TEXT NOT NULL,
    run_id TEXT UNIQUE NOT NULL,
    content TEXT NOT NULL,
    embedding vector({dim}) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_research_embeddings_company
    ON research_embeddings (company_name);

CREATE INDEX IF NOT EXISTS idx_research_embeddings_vector
    ON research_embeddings USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
""".format(dim=settings.embedding_dim)


async def setup() -> None:
    engine = create_async_engine(settings.database_url, echo=True)
    async with engine.begin() as conn:
        await conn.execute(text(DDL))
    print("Database schema initialized successfully.")


if __name__ == "__main__":
    asyncio.run(setup())
