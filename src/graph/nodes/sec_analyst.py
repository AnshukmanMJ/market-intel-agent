from __future__ import annotations

import asyncio

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import AgentFinding, GlobalAgentState, ToolResult
from src.tools.sec_edgar import fetch_sec_filings

log = structlog.get_logger()

SYSTEM_PROMPT = """You are a Financial Analyst specializing in SEC filings analysis.
Your job is to analyze public financial disclosures to extract competitive intelligence:
- Revenue trends and growth rates
- R&D spending as a signal of future strategy
- Risk factors that reveal competitive concerns
- Management commentary on competitive dynamics
- Significant acquisitions or divestitures

Produce a structured financial intelligence summary from the provided filings data.
"""


async def sec_analyst_node(state: GlobalAgentState) -> GlobalAgentState:
    agent_name = "sec_analyst"
    turns = state["agent_turns"].get(agent_name, 0) + 1
    if turns > settings.max_subagent_turns:
        log.warning("sec_analyst.max_turns", turns=turns)
        return {**state, "current_agent": agent_name}

    target = state["target_company"]
    query = state["query"]

    filing_types = ["10-K", "10-Q", "8-K"]
    results = await asyncio.gather(
        *[fetch_sec_filings(target, ft) for ft in filing_types],
        return_exceptions=True,
    )

    tool_results: list[ToolResult] = []
    for ft, r in zip(filing_types, results):
        if isinstance(r, Exception):
            tool_results.append(ToolResult(tool_name="sec_edgar", query=f"{target} {ft}", success=False, error=str(r)))
        else:
            tool_results.append(r)

    successful = [r for r in tool_results if r.success]
    context = "\n\n".join(
        f"Filing type: {r.query}\nData: {r.data}" for r in successful
    ) or "No SEC filing data available."

    llm = ChatOpenAI(
        model=settings.subagent_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=1024,
    )
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"Query: {query}\nTarget: {target}\n\nFiling Data:\n{context}"),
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

    log.info("sec_analyst.complete", tools_used=len(tool_results), successful=len(successful))
    return {**state, "agent_findings": new_findings, "tool_outputs": new_tool_outputs, "agent_turns": new_agent_turns}
