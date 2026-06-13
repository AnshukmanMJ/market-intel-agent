from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.graph.guardrails import guardrails_node
from src.graph.state import AgentFinding, ToolResult, initial_state


@pytest.mark.asyncio
async def test_guardrails_no_finding() -> None:
    state = initial_state("q", "ACME", ["news"], str(uuid.uuid4()))
    state["current_agent"] = "web_researcher"
    result = await guardrails_node(state)
    assert result["last_guardrail_result"] is not None
    assert not result["last_guardrail_result"].passed
    assert result["guardrail_failures"] == 1


@pytest.mark.asyncio
async def test_guardrails_passes_with_good_finding() -> None:
    state = initial_state("q", "ACME", ["news"], str(uuid.uuid4()))
    state["current_agent"] = "web_researcher"
    state["agent_findings"]["web_researcher"] = AgentFinding(
        agent_name="web_researcher",
        summary="Strong competitive analysis with citations.",
        raw_data=[ToolResult(tool_name="tavily_search", query="q", success=True, data="data")],
    )

    mock_response = MagicMock()
    mock_response.content = '{"factual_grounding": 0.9, "tool_call_success_rate": 1.0, "hallucination_risk": 0.9, "completeness": 0.85, "feedback": "good"}'

    with patch("src.graph.guardrails.ChatOpenAI") as MockLLM:
        instance = MockLLM.return_value
        instance.ainvoke = AsyncMock(return_value=mock_response)
        result = await guardrails_node(state)

    assert result["last_guardrail_result"].passed
    assert result["guardrail_failures"] == 0


@pytest.mark.asyncio
async def test_guardrails_max_failures_sets_failed_status() -> None:
    state = initial_state("q", "ACME", ["news"], str(uuid.uuid4()))
    state["current_agent"] = "web_researcher"
    state["guardrail_failures"] = 1  # one away from limit

    result = await guardrails_node(state)
    assert result["status"] == "failed"
