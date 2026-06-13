from __future__ import annotations

import json
import uuid

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from src.config import settings

log = structlog.get_logger()

_engine = create_async_engine(settings.database_url, echo=False)


async def store_embedding(
    session: AsyncSession,
    company_name: str,
    run_id: str,
    content: str,
    embedding: list[float],
) -> None:
    await session.execute(
        text(
            """
            INSERT INTO research_embeddings (id, company_name, run_id, content, embedding)
            VALUES (:id, :company_name, :run_id, :content, :embedding)
            ON CONFLICT (run_id) DO UPDATE
              SET content = EXCLUDED.content,
                  embedding = EXCLUDED.embedding,
                  updated_at = NOW()
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "company_name": company_name,
            "run_id": run_id,
            "content": content,
            "embedding": json.dumps(embedding),
        },
    )
    await session.commit()
    log.info("vector_store.stored", company=company_name, run_id=run_id)


async def retrieve_similar(
    session: AsyncSession,
    company_name: str,
    query_embedding: list[float],
    limit: int = 5,
) -> list[dict[str, str]]:
    result = await session.execute(
        text(
            """
            SELECT content, run_id, 1 - (embedding <=> :embedding) AS similarity
            FROM research_embeddings
            WHERE company_name = :company_name
            ORDER BY embedding <=> :embedding
            LIMIT :limit
            """
        ),
        {
            "company_name": company_name,
            "embedding": json.dumps(query_embedding),
            "limit": limit,
        },
    )
    rows = result.fetchall()
    return [{"content": r.content, "run_id": r.run_id, "similarity": r.similarity} for r in rows]
