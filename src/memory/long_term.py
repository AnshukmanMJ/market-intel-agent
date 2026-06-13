from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.config import settings
from src.tools.vector_store import retrieve_similar, store_embedding

log = structlog.get_logger()

_engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)  # type: ignore[call-overload]


async def _get_embedding(text: str) -> list[float]:
    import hashlib
    import random

    seed = int(hashlib.md5(text.encode()).hexdigest(), 16) % (2**32)
    rng = random.Random(seed)
    return [rng.gauss(0, 1) for _ in range(settings.embedding_dim)]


async def persist_run_summary(company_name: str, run_id: str, summary: str) -> None:
    try:
        embedding = await _get_embedding(summary)
        async with AsyncSessionLocal() as session:
            await store_embedding(session, company_name, run_id, summary, embedding)
        log.info("long_term.persisted", company=company_name, run_id=run_id)
    except Exception as exc:
        log.error("long_term.persist_error", error=str(exc))


async def retrieve_past_context(company_name: str, query: str, limit: int = 3) -> list[dict[str, str]]:
    try:
        embedding = await _get_embedding(query)
        async with AsyncSessionLocal() as session:
            results = await retrieve_similar(session, company_name, embedding, limit=limit)
        log.info("long_term.retrieved", company=company_name, count=len(results))
        return results
    except Exception as exc:
        log.error("long_term.retrieve_error", error=str(exc))
        return []
