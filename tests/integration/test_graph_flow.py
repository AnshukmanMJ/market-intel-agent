from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.graph.graph_builder import build_graph
from src.graph.state import AgentFinding, ToolResult, initial_state


def _mock_llm_response(content: str) -> MagicMock:
    resp = MagicMock()
    resp.content = content
    return resp


@pytest.mark.asyncio
@pytest.mark.timeout(60)
async def test_graph_completes_with_mocked_llm() -> None:
    """Full graph run with mocked LLM and tool calls — verifies state machine exits cleanly."""

    guardrail_json = '{"factual_grounding": 0.9, "tool_call_success_rate": 1.0, "hallucination_risk": 0.9, "completeness": 0.9, "feedback": "good"}'

    with (
        patch("src.graph.supervisor.ChatOpenAI") as MockSupervisorLLM,
        patch("src.graph.guardrails.ChatOpenAI") as MockGuardrailLLM,
        patch("src.graph.nodes.web_researcher.ChatOpenAI") as MockWebLLM,
        patch("src.graph.nodes.web_researcher.tavily_search") as mock_tavily,
        patch("src.graph.nodes.report_synthesizer.ChatOpenAI") as MockSynthLLM,
    ):
        MockSupervisorLLM.return_value.ainvoke = AsyncMock(
            return_value=_mock_llm_response("web_researcher")
        )
        MockGuardrailLLM.return_value.ainvoke = AsyncMock(
            return_value=_mock_llm_response(guardrail_json)
        )
        MockWebLLM.return_value.ainvoke = AsyncMock(
            return_value=_mock_llm_response("Web research summary: ACME has strong market position.")
        )
        MockSynthLLM.return_value.ainvoke = AsyncMock(
            return_value=_mock_llm_response("# Report\n## Executive Summary\nACME dominates.")
        )
        mock_tavily.return_value = ToolResult(
            tool_name="tavily_search", query="test", success=True, data='[{"title":"t","url":"u","content":"c"}]'
        )

        app = build_graph()
        state = initial_state("Analyze ACME", "ACME", ["competitors"], str(uuid.uuid4()))
        result = await app.ainvoke(state)

    assert result["status"] == "completed"
    assert result["final_report"] is not None
    assert "web_researcher" in result["agent_findings"]
