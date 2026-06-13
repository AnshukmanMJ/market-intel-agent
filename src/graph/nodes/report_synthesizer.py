from __future__ import annotations

import datetime

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import AgentFinding, Citation, GlobalAgentState

log = structlog.get_logger()

SYSTEM_PROMPT = """You are a Senior Competitive Intelligence Analyst writing an executive report.
Synthesize findings from multiple research agents into a structured analyst-grade report.

Report structure:
# Competitive Intelligence Report: {company}

## Executive Summary
[3-5 sentence high-level summary]

## Financial Position
[From SEC analyst findings]

## Competitive Landscape
[From web researcher findings]

## IP & Technology Portfolio
[From patent scout findings]

## Market Sentiment
[From sentiment analyst findings]

## Strategic Implications
[Cross-cutting insights and recommendations]

## Key Risks
[Top 3-5 competitive risks]

## Citations
[List all sources referenced]

Be precise, cite specific data points, and avoid unsupported assertions.
"""


async def report_synthesizer_node(state: GlobalAgentState) -> GlobalAgentState:
    agent_name = "report_synthesizer"
    turns = state["agent_turns"].get(agent_name, 0) + 1
    if turns > settings.max_subagent_turns:
        log.warning("report_synthesizer.max_turns", turns=turns)
        return {**state, "current_agent": agent_name}

    target = state["target_company"]
    query = state["query"]
    findings: dict[str, AgentFinding] = state["agent_findings"]

    findings_text = ""
    for agent, finding in findings.items():
        findings_text += f"\n\n### {agent.replace('_', ' ').title()} Findings\n{finding.summary}"

    llm = ChatOpenAI(
        model=settings.synthesis_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=4096,
    )
    messages = [
        SystemMessage(content=SYSTEM_PROMPT.replace("{company}", target)),
        HumanMessage(
            content=(
                f"Research Query: {query}\n"
                f"Target Company: {target}\n"
                f"Agent Findings:{findings_text}"
            )
        ),
    ]
    response = await llm.ainvoke(messages)
    final_report = str(response.content)

    citations: list[Citation] = []
    for agent, finding in findings.items():
        for tool_result in finding.raw_data:
            if tool_result.success and tool_result.data:
                citations.append(
                    Citation(
                        source=tool_result.tool_name,
                        url=None,
                        excerpt=str(tool_result.data)[:200],
                        agent_name=agent,
                    )
                )

    new_findings = {**findings, agent_name: AgentFinding(agent_name=agent_name, summary=final_report[:500])}
    new_agent_turns = {**state["agent_turns"], agent_name: turns}

    metadata = state["run_metadata"]
    metadata.end_time = datetime.datetime.utcnow().isoformat()

    log.info("report_synthesizer.complete", report_length=len(final_report), citations=len(citations))
    return {
        **state,
        "final_report": final_report,
        "citations": citations,
        "agent_findings": new_findings,
        "agent_turns": new_agent_turns,
        "status": "completed",
        "run_metadata": metadata,
    }
