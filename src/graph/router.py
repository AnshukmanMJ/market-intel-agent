from __future__ import annotations

from src.graph.state import GlobalAgentState


def route_after_supervisor(state: GlobalAgentState) -> str:
    if state["status"] in ("max_turns_exceeded", "failed"):
        return "end"
    agent = state["current_agent"]
    if agent == "FINISH":
        return "end"
    return agent


def route_after_guardrails(state: GlobalAgentState) -> str:
    result = state["last_guardrail_result"]
    if state["status"] in ("max_turns_exceeded", "failed"):
        return "end"
    if result is None or result.passed:
        return "report_synthesizer" if state["current_agent"] == "report_synthesizer" else "supervisor"
    return "supervisor"
