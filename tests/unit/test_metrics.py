from __future__ import annotations

import uuid

from src.evaluation.metrics import compute_metrics
from src.graph.state import ToolResult, initial_state


def test_metrics_empty_run() -> None:
    state = initial_state("q", "ACME", ["news"], str(uuid.uuid4()))
    metrics = compute_metrics(state, elapsed_ms=1000)
    assert metrics.tool_success_rate == 0.0
    assert metrics.latency_ms == 1000


def test_metrics_partial_success() -> None:
    state = initial_state("q", "ACME", ["news"], str(uuid.uuid4()))
    state["tool_outputs"] = [
        ToolResult(tool_name="t", query="q", success=True),
        ToolResult(tool_name="t", query="q", success=True),
        ToolResult(tool_name="t", query="q", success=False, error="err"),
    ]
    metrics = compute_metrics(state, elapsed_ms=500)
    assert abs(metrics.tool_success_rate - 2 / 3) < 0.01
    assert metrics.total_tool_calls == 3
    assert metrics.successful_tool_calls == 2
