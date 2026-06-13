# Evaluation Rubrics

## Guardrails Node Rubric (per-agent output)

| Dimension | Weight | Pass Threshold | Description |
|-----------|--------|----------------|-------------|
| factual_grounding | 0.25 | ≥ 0.7 | Claims backed by tool_outputs? |
| tool_call_success_rate | 0.25 | ≥ 0.7 | Ratio successful/total tool calls |
| hallucination_risk | 0.25 | ≥ 0.7 | Inverted risk score (1.0 = safe) |
| completeness | 0.25 | ≥ 0.7 | Did agent fulfill its sub-task? |

All four dimensions must individually meet threshold to pass.

## LLM-as-Judge Report Rubric (final report)

| Dimension | Target | Description |
|-----------|--------|-------------|
| factual_accuracy | ≥ 7/10 | Claims are precise and verifiable |
| completeness | ≥ 7/10 | All research dimensions addressed |
| actionability | ≥ 7/10 | Clear strategic insights present |
| citation_quality | ≥ 7/10 | Sources cited and traceable |
| clarity | ≥ 7/10 | Well-structured, readable prose |

## System-Level Targets

| Metric | Target |
|--------|--------|
| Tool selection accuracy | ≥ 90% |
| Report factual grounding | ≥ 85% |
| End-to-end latency (p95) | ≤ 45s |
| Guardrail false positive rate | ≤ 10% |
| Token cost per report | ≤ $0.25 |
| Max turn termination coverage | 100% |
