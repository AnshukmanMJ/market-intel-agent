"""Seed test embeddings for development and testing."""
from __future__ import annotations

import asyncio
import random
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.config import settings
from src.tools.vector_store import store_embedding

_engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)  # type: ignore[call-overload]

TEST_DATA = [
    ("Salesforce", "CRM market leader with strong ecosystem. Revenue $35B FY2024. Key risks: Microsoft competition."),
    ("Salesforce", "Acquired Slack for $27.7B. Einstein AI integration driving platform differentiation."),
    ("OpenAI", "Foundation model provider. GPT-4 dominant in enterprise. Microsoft partnership key distribution."),
    ("NVIDIA", "H100 GPU dominates AI training market. Data center revenue $47B FY2024. AMD lagging."),
]


async def seed() -> None:
    async with AsyncSessionLocal() as session:
        for company, content in TEST_DATA:
            embedding = [random.gauss(0, 1) for _ in range(settings.embedding_dim)]
            await store_embedding(session, company, str(uuid.uuid4()), content, embedding)
    print(f"Seeded {len(TEST_DATA)} test records.")


if __name__ == "__main__":
    asyncio.run(seed())
