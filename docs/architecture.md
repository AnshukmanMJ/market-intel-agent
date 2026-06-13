# Architecture: Market Intelligence Agent System

## 1. System Overview

A production-grade multi-agent system implementing a Supervisor → Sub-Agent → Synthesis topology.
Accepts a competitor or market domain as input, autonomously orchestrates specialized AI agents,
and delivers a structured analyst-grade competitive intelligence report.

## 2. Agent Topology

```
User Request
     │
     ▼
[Supervisor Node] ──── routes by task_type ────►  [Web Researcher]
     │                                             [SEC Analyst]     ← sequential dispatch
     │                                             [Patent Scout]
     │                                             [Sentiment Analyst]
     │
     ▼
[Guardrails Node] ──── fails rubric? ──► back to Supervisor
     │
     ▼ passes rubric
[Report Synthesizer]
     │
     ▼
[Output + Memory Persist]
```

## 3. State Machine

Single `GlobalAgentState` TypedDict flows through all nodes. Never passes data outside state.

Turn limits:
- Supervisor: max 10 turns (configurable via `MAX_SUPERVISOR_TURNS`)
- Each sub-agent: max 3 turns (configurable via `MAX_SUBAGENT_TURNS`)
- Guardrail failures: max 2 before `status: "failed"`

## 4. Memory Architecture

- **Short-term**: `state["messages"]` capped at 20, distilled via `memory/short_term.py`
- **Long-term**: PostgreSQL + pgvector, embeddings keyed by `(company_name, run_id)`
- **Tool cache**: In-memory dict with planned Redis backend, 24h TTL

## 5. Model Selection

| Task | Model |
|------|-------|
| Supervisor routing | `nvidia/nemotron-3-super-120b-a12b:free` |
| Sub-agent ReAct | `nvidia/nemotron-3-super-120b-a12b:free` |
| Guardrails reflection | `nvidia/nemotron-3-super-120b-a12b:free` |
| Final synthesis | `nvidia/nemotron-3-super-120b-a12b:free` |
