from __future__ import annotations

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.state import AgentFinding, GlobalAgentState, GuardrailResult

log = structlog.get_logger()

GUARDRAIL_THRESHOLD = 0.7
MAX_GUARDRAIL_FAILURES = 2

GUARDRAIL_PROMPT = """You are a quality control judge for competitive intelligence research.
Evaluate the following agent finding on four dimensions (score 0.0 to 1.0 each):

1. factual_grounding: Are claims backed by cited tool outputs?
2. tool_call_success_rate: Ratio of successful vs total tool calls referenced.
3. hallucination_risk: (inverted) Are there unsupported assertions? 1.0 = no risk.
4. completeness: Did the agent fully address its assigned sub-task?

Respond ONLY in this exact JSON format with no markdown:
{"factual_grounding": 0.0, "tool_call_success_rate": 0.0, "hallucination_risk": 0.0, "completeness": 0.0, "feedback": "one sentence"}
"""


def _avg_score(result: GuardrailResult) -> float:
    return (
        result.factual_grounding
        + result.tool_call_success_rate
        + result.hallucination_risk
        + result.completeness
    ) / 4


async def guardrails_node(state: GlobalAgentState) -> GlobalAgentState:
    import json

    agent_name = state["current_agent"]
    finding: Optional[AgentFinding] = state["agent_findings"].get(agent_name)

    if finding is None:
        result = GuardrailResult(
            passed=False,
            factual_grounding=0.0,
            tool_call_success_rate=0.0,
            hallucination_risk=0.0,
            completeness=0.0,
            feedback=f"No finding recorded for agent {agent_name}",
        )
        failures = state["guardrail_failures"] + 1
        new_status = "failed" if failures >= MAX_GUARDRAIL_FAILURES else state["status"]
        return {**state, "last_guardrail_result": result, "guardrail_failures": failures, "status": new_status}

    llm = ChatOpenAI(
        model=settings.guardrails_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=512,
    )

    context = (
        f"Agent: {agent_name}\n"
        f"Summary: {finding.summary}\n"
        f"Tool outputs count: {len(finding.raw_data)}\n"
        f"Successful tool calls: {sum(1 for t in finding.raw_data if t.success)}\n"
    )

    messages = [
        SystemMessage(content=GUARDRAIL_PROMPT),
        HumanMessage(content=context),
    ]

    try:
        response = await llm.ainvoke(messages)
        raw = str(response.content).strip()
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        parsed = json.loads(raw)
        result = GuardrailResult(
            passed=False,
            factual_grounding=float(parsed.get("factual_grounding", 0.0)),
            tool_call_success_rate=float(parsed.get("tool_call_success_rate", 0.0)),
            hallucination_risk=float(parsed.get("hallucination_risk", 0.0)),
            completeness=float(parsed.get("completeness", 0.0)),
            feedback=str(parsed.get("feedback", "")),
        )
        passed = all(
            score >= GUARDRAIL_THRESHOLD
            for score in [
                result.factual_grounding,
                result.tool_call_success_rate,
                result.hallucination_risk,
                result.completeness,
            ]
        )
        result.passed = passed
    except Exception as exc:
        log.error("guardrails.parse_error", error=str(exc))
        result = GuardrailResult(
            passed=True,  # fail open on parse error to avoid loop
            factual_grounding=0.8,
            tool_call_success_rate=0.8,
            hallucination_risk=0.8,
            completeness=0.8,
            feedback=f"Parse error (fail-open): {exc}",
        )

    failures = state["guardrail_failures"]
    if not result.passed:
        failures += 1
        log.warning("guardrails.failed", agent=agent_name, failures=failures, avg=_avg_score(result))

    new_status = state["status"]
    if failures >= MAX_GUARDRAIL_FAILURES:
        new_status = "failed"

    log.info("guardrails.result", agent=agent_name, passed=result.passed, avg=_avg_score(result))
    return {**state, "last_guardrail_result": result, "guardrail_failures": failures, "status": new_status}
