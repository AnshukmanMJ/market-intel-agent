from __future__ import annotations

import uuid

import pytest

from src.graph.router import route_after_guardrails, route_after_supervisor
from src.graph.state import GuardrailResult, RunMetadata, initial_state


def _state(**overrides):  # type: ignore[no-untyped-def]
    s = initial_state("q", "ACME", ["news"], str(uuid.uuid4()))
    return {**s, **overrides}


def test_route_supervisor_to_agent() -> None:
    state = _state(current_agent="web_researcher", status="running")
    assert route_after_supervisor(state) == "web_researcher"


def test_route_supervisor_finish() -> None:
    state = _state(current_agent="FINISH", status="running")
    assert route_after_supervisor(state) == "end"


def test_route_supervisor_max_turns() -> None:
    state = _state(current_agent="web_researcher", status="max_turns_exceeded")
    assert route_after_supervisor(state) == "end"


def test_route_guardrails_passed() -> None:
    result = GuardrailResult(passed=True, factual_grounding=0.9, tool_call_success_rate=0.9, hallucination_risk=0.9, completeness=0.9, feedback="ok")
    state = _state(current_agent="web_researcher", last_guardrail_result=result, status="running")
    assert route_after_guardrails(state) == "supervisor"


def test_route_guardrails_failed() -> None:
    result = GuardrailResult(passed=False, factual_grounding=0.3, tool_call_success_rate=0.3, hallucination_risk=0.3, completeness=0.3, feedback="low quality")
    state = _state(current_agent="web_researcher", last_guardrail_result=result, status="running")
    assert route_after_guardrails(state) == "supervisor"
