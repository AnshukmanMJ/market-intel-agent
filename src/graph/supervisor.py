from __future__ import annotations

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import GlobalAgentState

log = structlog.get_logger()

SUPERVISOR_SYSTEM_PROMPT = """You are the Supervisor of a competitive intelligence research squad.
Your job is to analyze the research query and decide which specialized agents to dispatch next.

Available agents:
- web_researcher: Scrapes web and searches for general competitive intelligence
- sec_analyst: Analyzes SEC EDGAR filings and financial data
- patent_scout: Searches USPTO and Google Patents for IP intelligence
- sentiment_analyst: Analyzes news sentiment and social media signals
- report_synthesizer: Synthesizes all findings into a final report (call last)

Rules:
1. Dispatch agents based on the research_scope list in the state.
2. Each agent should be called at most once per run (check agent_findings keys).
3. When all required agents have reported findings, dispatch report_synthesizer.
4. Return ONLY the agent name to dispatch next (one of the names above).
5. Return "FINISH" if the report_synthesizer has already run.
"""


async def supervisor_node(state: GlobalAgentState) -> GlobalAgentState:
    turns = state["supervisor_turns"] + 1
    if turns > settings.max_supervisor_turns:
        log.warning("supervisor.max_turns_exceeded", turns=turns)
        return {**state, "supervisor_turns": turns, "status": "max_turns_exceeded"}

    llm = ChatOpenAI(
        model=settings.supervisor_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=256,
    )

    completed_agents = set(state["agent_findings"].keys())
    scope = set(state["research_scope"])

    scope_to_agent: dict[str, str] = {
        "financials": "sec_analyst",
        "patents": "patent_scout",
        "news": "sentiment_analyst",
        "competitors": "web_researcher",
    }

    pending_agents = [
        scope_to_agent[s]
        for s in scope
        if s in scope_to_agent and scope_to_agent[s] not in completed_agents
    ]

    if not pending_agents and "report_synthesizer" not in completed_agents:
        next_agent = "report_synthesizer"
    elif not pending_agents:
        next_agent = "FINISH"
    else:
        context = (
            f"Query: {state['query']}\n"
            f"Target: {state['target_company']}\n"
            f"Scope: {state['research_scope']}\n"
            f"Completed agents: {list(completed_agents)}\n"
            f"Pending agents: {pending_agents}\n"
            "Which agent should run next? Reply with just the agent name."
        )
        messages = [
            SystemMessage(content=SUPERVISOR_SYSTEM_PROMPT),
            HumanMessage(content=context),
        ]
        response = await llm.ainvoke(messages)
        raw = str(response.content).strip()
        next_agent = raw if raw in pending_agents else pending_agents[0]

    log.info("supervisor.dispatch", next_agent=next_agent, turn=turns)
    return {**state, "supervisor_turns": turns, "current_agent": next_agent}
