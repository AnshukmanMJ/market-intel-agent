from __future__ import annotations

import operator
import uuid
from typing import get_args, get_type_hints

import pytest

from src.graph.state import GlobalAgentState, ToolResult, initial_state


def test_initial_state_defaults() -> None:
    state = initial_state(
        query="Analyze Salesforce",
        target_company="Salesforce",
        research_scope=["financials", "news"],
        run_id=str(uuid.uuid4()),
    )
    assert state["status"] == "running"
    assert state["supervisor_turns"] == 0
    assert state["guardrail_failures"] == 0
    assert state["final_report"] is None
    assert state["current_agent"] == "supervisor"


def test_tool_result_success() -> None:
    result = ToolResult(tool_name="tavily_search", query="test", success=True, data={"results": []})
    assert result.success
    assert result.error is None


def test_tool_result_failure() -> None:
    result = ToolResult(tool_name="tavily_search", query="test", success=False, error="API error")
    assert not result.success
    assert result.error == "API error"


def test_state_is_typed_dict() -> None:
    state = initial_state("q", "Company", ["news"], "run-1")
    assert isinstance(state, dict)
    assert "query" in state
    assert "tool_outputs" in state


def test_tool_outputs_has_add_reducer() -> None:
    hints = get_type_hints(GlobalAgentState, include_extras=True)
    args = get_args(hints["tool_outputs"])
    assert args[1] is operator.add


def test_citations_has_add_reducer() -> None:
    hints = get_type_hints(GlobalAgentState, include_extras=True)
    args = get_args(hints["citations"])
    assert args[1] is operator.add


def test_messages_has_add_reducer() -> None:
    hints = get_type_hints(GlobalAgentState, include_extras=True)
    args = get_args(hints["messages"])
    assert args[1] is operator.add


def test_reducer_appends_tool_outputs() -> None:
    hints = get_type_hints(GlobalAgentState, include_extras=True)
    reducer = get_args(hints["tool_outputs"])[1]
    a = [ToolResult(tool_name="a", query="q1", success=True)]
    b = [ToolResult(tool_name="b", query="q2", success=True)]
    assert reducer(a, b) == a + b
