from __future__ import annotations

import asyncio

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import AgentFinding, GlobalAgentState, ToolResult
from src.tools.tavily_search import tavily_search

log = structlog.get_logger()

SYSTEM_PROMPT = """You are a Sentiment & News Intelligence Analyst.
Your job is to analyze news coverage and social signals to extract competitive intelligence:
- Overall sentiment trend (bullish/bearish/neutral)
- Key narrative themes in media coverage
- Customer and partner sentiment signals
- Analyst and investor sentiment
- Emerging competitive threats mentioned in coverage
- Reputational risks and opportunities

Score overall sentiment on a scale of -1.0 (very negative) to +1.0 (very positive).
Produce a structured sentiment intelligence summary.
"""


async def sentiment_analyst_node(state: GlobalAgentState) -> GlobalAgentState:
    agent_name = "sentiment_analyst"
    turns = state["agent_turns"].get(agent_name, 0) + 1
    if turns > settings.max_subagent_turns:
        log.warning("sentiment_analyst.max_turns", turns=turns)
        return {**state, "current_agent": agent_name}

    target = state["target_company"]
    query = state["query"]

    search_queries = [
        f"{target} news sentiment analyst opinion 2025",
        f"{target} customer reviews complaints praise",
        f"{target} competitor threat market analysis",
    ]

    results = await asyncio.gather(
        *[tavily_search(q) for q in search_queries],
        return_exceptions=True,
    )

    tool_results: list[ToolResult] = []
    for q, r in zip(search_queries, results):
        if isinstance(r, Exception):
            tool_results.append(ToolResult(tool_name="tavily_search", query=q, success=False, error=str(r)))
        else:
            tool_results.append(r)

    successful = [r for r in tool_results if r.success]
    context = "\n\n".join(
        f"Search: {r.query}\nResults: {r.data}" for r in successful
    ) or "No sentiment data available."

    llm = ChatOpenAI(
        model=settings.subagent_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=1024,
    )
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"Query: {query}\nTarget: {target}\n\nNews & Social Data:\n{context}"),
    ]
    response = await llm.ainvoke(messages)
    summary = str(response.content)

    finding = AgentFinding(
        agent_name=agent_name,
        summary=summary,
        raw_data=tool_results,
        confidence=len(successful) / max(len(tool_results), 1),
    )

    new_findings = {**state["agent_findings"], agent_name: finding}
    new_tool_outputs = list(state["tool_outputs"]) + tool_results
    new_agent_turns = {**state["agent_turns"], agent_name: turns}

    log.info("sentiment_analyst.complete", tools_used=len(tool_results), successful=len(successful))
    return {**state, "agent_findings": new_findings, "tool_outputs": new_tool_outputs, "agent_turns": new_agent_turns}
