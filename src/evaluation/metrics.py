from __future__ import annotations

import time
from dataclasses import dataclass, field

from src.graph.state import GlobalAgentState


@dataclass
class RunMetrics:
    run_id: str
    target_company: str
    status: str
    latency_ms: int
    total_tool_calls: int
    successful_tool_calls: int
    guardrail_failures: int
    token_estimate: int = 0
    estimated_cost_usd: float = 0.0
    report_length: int = 0
    citation_count: int = 0

    @property
    def tool_success_rate(self) -> float:
        if self.total_tool_calls == 0:
            return 0.0
        return self.successful_tool_calls / self.total_tool_calls


def compute_metrics(state: GlobalAgentState, elapsed_ms: int) -> RunMetrics:
    tool_outputs = state.get("tool_outputs", [])
    successful = sum(1 for t in tool_outputs if t.success)
    report = state.get("final_report") or ""
    citations = state.get("citations", [])

    return RunMetrics(
        run_id=state["run_metadata"].run_id,
        target_company=state["target_company"],
        status=state["status"],
        latency_ms=elapsed_ms,
        total_tool_calls=len(tool_outputs),
        successful_tool_calls=successful,
        guardrail_failures=state.get("guardrail_failures", 0),
        report_length=len(report),
        citation_count=len(citations),
    )
