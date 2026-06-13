from __future__ import annotations

import asyncio

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import AgentFinding, GlobalAgentState, ToolResult
from src.tools.patent_api import search_patents

log = structlog.get_logger()

SYSTEM_PROMPT = """You are a Patent Intelligence Analyst specializing in IP landscape analysis.
Your job is to analyze patent filings to understand competitive positioning:
- Core technology areas protected by patents
- R&D investment signals from filing velocity
- Potential IP barriers to entry in key markets
- Patent citation networks revealing tech dependencies
- Recent filings indicating future product directions

Produce a structured IP intelligence summary from the provided patent data.
"""


async def patent_scout_node(state: GlobalAgentState) -> GlobalAgentState:
    agent_name = "patent_scout"
    turns = state["agent_turns"].get(agent_name, 0) + 1
    if turns > settings.max_subagent_turns:
        log.warning("patent_scout.max_turns", turns=turns)
        return {**state, "current_agent": agent_name}

    target = state["target_company"]
    query = state["query"]

    search_queries = [
        f"assignee:{target} recent filings",
        f"{target} AI machine learning patents",
        f"{target} core technology patents",
    ]

    results = await asyncio.gather(
        *[search_patents(q) for q in search_queries],
        return_exceptions=True,
    )

    tool_results: list[ToolResult] = []
    for q, r in zip(search_queries, results):
        if isinstance(r, Exception):
            tool_results.append(ToolResult(tool_name="patent_api", query=q, success=False, error=str(r)))
        else:
            tool_results.append(r)

    successful = [r for r in tool_results if r.success]
    context = "\n\n".join(
        f"Query: {r.query}\nResults: {r.data}" for r in successful
    ) or "No patent data available."

    llm = ChatOpenAI(
        model=settings.subagent_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=1024,
    )
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"Query: {query}\nTarget: {target}\n\nPatent Data:\n{context}"),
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

    log.info("patent_scout.complete", tools_used=len(tool_results), successful=len(successful))
    return {**state, "agent_findings": new_findings, "tool_outputs": new_tool_outputs, "agent_turns": new_agent_turns}
