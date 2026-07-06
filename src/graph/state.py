from __future__ import annotations

import operator
from dataclasses import dataclass, field
from typing import Annotated, Any, Dict, List, Literal, Optional

from langchain_core.messages import BaseMessage
from typing_extensions import TypedDict


@dataclass
class ToolResult:
    tool_name: str
    query: str
    success: bool
    data: Any = None
    error: Optional[str] = None


@dataclass
class AgentFinding:
    agent_name: str
    summary: str
    raw_data: List[ToolResult] = field(default_factory=list)
    confidence: float = 1.0


@dataclass
class Citation:
    source: str
    url: Optional[str]
    excerpt: str
    agent_name: str


@dataclass
class GuardrailResult:
    passed: bool
    factual_grounding: float
    tool_call_success_rate: float
    hallucination_risk: float
    completeness: float
    feedback: str


@dataclass
class RunMetadata:
    run_id: str
    start_time: str
    end_time: Optional[str] = None
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: int = 0


class GlobalAgentState(TypedDict):
    # Inputs
    query: str
    target_company: str
    research_scope: List[str]

    # Execution tracking
    current_agent: str
    supervisor_turns: int
    agent_turns: Dict[str, int]
    status: Literal["running", "completed", "failed", "max_turns_exceeded"]

    # Data accumulation
    messages: Annotated[List[BaseMessage], operator.add]
    tool_outputs: Annotated[List[ToolResult], operator.add]
    agent_findings: Dict[str, AgentFinding]

    # Guardrails
    guardrail_failures: int
    last_guardrail_result: Optional[GuardrailResult]

    # Output
    final_report: Optional[str]
    citations: Annotated[List[Citation], operator.add]
    run_metadata: RunMetadata


def initial_state(
    query: str,
    target_company: str,
    research_scope: List[str],
    run_id: str,
) -> GlobalAgentState:
    import datetime

    return GlobalAgentState(
        query=query,
        target_company=target_company,
        research_scope=research_scope,
        current_agent="supervisor",
        supervisor_turns=0,
        agent_turns={},
        status="running",
        messages=[],
        tool_outputs=[],
        agent_findings={},
        guardrail_failures=0,
        last_guardrail_result=None,
        final_report=None,
        citations=[],
        run_metadata=RunMetadata(
            run_id=run_id,
            start_time=datetime.datetime.utcnow().isoformat(),
        ),
    )
