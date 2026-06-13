from __future__ import annotations

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from src.config import settings

log = structlog.get_logger()

DISTILL_PROMPT = """Summarize the following conversation messages into a single concise summary
that preserves all key facts, findings, and decisions. The summary will be used as context
for continuing the research task. Be factual and complete."""


async def distill_messages(messages: list[BaseMessage]) -> list[BaseMessage]:
    if len(messages) <= settings.short_term_message_cap:
        return messages

    log.info("short_term.distilling", message_count=len(messages))
    llm = ChatOpenAI(
        model=settings.subagent_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=1024,
    )

    content = "\n".join(f"{m.__class__.__name__}: {m.content}" for m in messages)
    response = await llm.ainvoke(
        [SystemMessage(content=DISTILL_PROMPT), HumanMessage(content=content)]
    )
    distilled = HumanMessage(content=f"[DISTILLED CONTEXT]\n{response.content}")
    log.info("short_term.distilled", original=len(messages), distilled_to=1)
    return [distilled]
