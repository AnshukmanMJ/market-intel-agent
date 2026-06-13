from __future__ import annotations

import argparse
import asyncio
import uuid

import structlog
from langgraph.graph import END, StateGraph

from src.graph.guardrails import guardrails_node
from src.graph.nodes.patent_scout import patent_scout_node
from src.graph.nodes.report_synthesizer import report_synthesizer_node
from src.graph.nodes.sec_analyst import sec_analyst_node
from src.graph.nodes.sentiment_analyst import sentiment_analyst_node
from src.graph.nodes.web_researcher import web_researcher_node
from src.graph.router import route_after_guardrails, route_after_supervisor
from src.graph.state import GlobalAgentState, initial_state
from src.graph.supervisor import supervisor_node

log = structlog.get_logger()


def build_graph() -> StateGraph:
    graph = StateGraph(GlobalAgentState)

    graph.add_node("supervisor", supervisor_node)
    graph.add_node("web_researcher", web_researcher_node)
    graph.add_node("sec_analyst", sec_analyst_node)
    graph.add_node("patent_scout", patent_scout_node)
    graph.add_node("sentiment_analyst", sentiment_analyst_node)
    graph.add_node("report_synthesizer", report_synthesizer_node)
    graph.add_node("guardrails", guardrails_node)

    graph.set_entry_point("supervisor")

    graph.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        {
            "web_researcher": "web_researcher",
            "sec_analyst": "sec_analyst",
            "patent_scout": "patent_scout",
            "sentiment_analyst": "sentiment_analyst",
            "report_synthesizer": "report_synthesizer",
            "end": END,
        },
    )

    for agent in ["web_researcher", "sec_analyst", "patent_scout", "sentiment_analyst"]:
        graph.add_edge(agent, "guardrails")

    graph.add_conditional_edges(
        "guardrails",
        route_after_guardrails,
        {
            "supervisor": "supervisor",
            "report_synthesizer": "report_synthesizer",
            "end": END,
        },
    )

    graph.add_edge("report_synthesizer", END)

    return graph.compile()


async def run_query(query: str, target_company: str, research_scope: list[str]) -> GlobalAgentState:
    app = build_graph()
    run_id = str(uuid.uuid4())
    state = initial_state(query=query, target_company=target_company, research_scope=research_scope, run_id=run_id)
    log.info("graph.run_start", query=query, target=target_company, run_id=run_id)
    result = await app.ainvoke(state)
    log.info("graph.run_complete", status=result["status"], run_id=run_id)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Market Intelligence Agent CLI")
    parser.add_argument("--query", required=True, help="Research query")
    parser.add_argument("--company", required=True, help="Target company")
    parser.add_argument(
        "--scope",
        nargs="+",
        default=["financials", "patents", "news", "competitors"],
        help="Research scope",
    )
    args = parser.parse_args()

    result = asyncio.run(run_query(args.query, args.company, args.scope))
    if result["final_report"]:
        print(result["final_report"])
    else:
        print(f"Run ended with status: {result['status']}")
