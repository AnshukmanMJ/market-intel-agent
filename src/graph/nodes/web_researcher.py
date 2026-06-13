from __future__ import annotations

import asyncio

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import AgentFinding, GlobalAgentState, ToolResult
from src.tools.tavily_search import tavily_search

log = structlog.get_logger()

SYSTEM_PROMPT = """You are a Web Research Analyst specializing in competitive intelligence.
Your job is to gather public information about companies including:
- Market positioning and strategy
- Product offerings and pricing
- Recent news and announcements
- Key partnerships and customers
- Leadership and organizational changes

Analyze the provided search results and produce a concise, factual summary.
Focus on competitive insights relevant to the query.
"""


async def web_researcher_node(state: GlobalAgentState) -> GlobalAgentState:
    agent_name = "web_researcher"
    turns = state["agent_turns"].get(agent_name, 0) + 1
    if turns > settings.max_subagent_turns:
        log.warning("web_researcher.max_turns", turns=turns)
        return {**state, "current_agent": agent_name}

    target = state["target_company"]
    query = state["query"]

    search_queries = [
        f"{target} competitive strategy 2024 2025",
        f"{target} products pricing market share",
        f"{target} recent news partnerships",
    ]

    tool_results: list[ToolResult] = []
    results = await asyncio.gather(
        *[tavily_search(q) for q in search_queries],
        return_exceptions=True,
    )

    for q, r in zip(search_queries, results):
        if isinstance(r, Exception):
            tool_results.append(ToolResult(tool_name="tavily_search", query=q, success=False, error=str(r)))
        else:
            tool_results.append(r)

    successful = [r for r in tool_results if r.success]
    context = "\n\n".join(
        f"Search: {r.query}\nResults: {r.data}" for r in successful
    ) or "No search results available."

    llm = ChatOpenAI(
        model=settings.subagent_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=1024,
    )
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"Query: {query}\nTarget: {target}\n\nSearch Results:\n{context}"),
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

    log.info("web_researcher.complete", tools_used=len(tool_results), successful=len(successful))
    return {**state, "agent_findings": new_findings, "tool_outputs": new_tool_outputs, "agent_turns": new_agent_turns}
