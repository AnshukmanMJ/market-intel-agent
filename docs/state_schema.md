# State Schema Reference

## GlobalAgentState (TypedDict)

```python
query: str                          # Original research query
target_company: str                 # Company being researched
research_scope: list[str]           # ["financials","patents","news","competitors"]

current_agent: str                  # Which node runs next
supervisor_turns: int               # Decrements hard stop at MAX_SUPERVISOR_TURNS
agent_turns: dict[str, int]         # Per-agent turn counters
status: Literal[...]                # "running"|"completed"|"failed"|"max_turns_exceeded"

messages: list[BaseMessage]         # Distilled at SHORT_TERM_MESSAGE_CAP
tool_outputs: list[ToolResult]      # Append-only within a run
agent_findings: dict[str, AgentFinding]  # Keyed by agent name

guardrail_failures: int             # Max 2 before status → "failed"
last_guardrail_result: GuardrailResult | None

final_report: str | None            # Set by report_synthesizer
citations: list[Citation]
run_metadata: RunMetadata           # tokens, latency, cost
```

## Supporting Dataclasses

### ToolResult
```python
tool_name: str
query: str
success: bool
data: Any | None
error: str | None
```

### AgentFinding
```python
agent_name: str
summary: str
raw_data: list[ToolResult]
confidence: float  # 0–1, ratio of successful tool calls
```

### GuardrailResult
```python
passed: bool
factual_grounding: float   # 0–1
tool_call_success_rate: float
hallucination_risk: float  # 1.0 = no risk
completeness: float
feedback: str
```
