# Market Intelligence Agent

> A production-grade multi-agent system that accepts any company as input, autonomously orchestrates a squad of specialized AI research agents, and delivers a structured analyst-grade competitive intelligence report.

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=flat&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-1C3A5E?style=flat)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-14-black?style=flat&logo=next.js&logoColor=white)
![OpenRouter](https://img.shields.io/badge/OpenRouter-Nemotron-6D28D9?style=flat)
![License](https://img.shields.io/badge/license-MIT-green?style=flat)

---

## Overview

This project is a hands-on implementation of the patterns and principles from **[Building Applications with AI Agents](https://www.oreilly.com/library/view/building-applications-with/9781098176495/)** (O'Reilly). It translates the book's theoretical frameworks into a fully operational system — covering multi-agent topology design, structured state machines, tool-augmented reasoning, dual-layer memory architecture, and LLM-as-judge evaluation.

The system answers the question: *"What does it take to build a real multi-agent pipeline that is reliable, observable, and actually ships?"*
(P.S. This was a long term project that I had been working on for the past 3-4 months, properly documenting and writing code instead of my usual github works that are not presented properly. My frontend was much of a copy that I had already used for many different projects so excuse me for the old UI. Also I ended up using GlobalDict, which takes up memory in every hop to query, which I should have done with Annotated in LangChain. And first project with docker as such, so open for suggestions to improve on.)

---

## Applied Learnings from the O'Reilly Book

| Book Concept | Implementation in This Project |
|---|---|
| **Supervisor–Subagent Topology** | `SupervisorNode` routes tasks to four specialized sub-agents based on `research_scope`; each agent owns a narrow vertical (web, SEC filings, patents, sentiment) |
| **Structured Agent State** | Single `GlobalAgentState` TypedDict flows through every graph node — no side-channel data passing, enabling full reproducibility and checkpointing |
| **Tool-Augmented ReAct Loop** | Each sub-agent runs `asyncio.gather()` across 3 parallel tool calls, then synthesizes the results with an LLM — the canonical ReAct observe-think-act cycle |
| **Dual-Layer Memory** | Short-term: in-context message list capped at 20, distilled via LLM when exceeded. Long-term: PostgreSQL + pgvector embeddings keyed by `(company, run_id)`, seeded at session start |
| **Reflection & Self-Correction** | Dedicated `GuardrailsNode` scores every agent output on four dimensions (factual grounding, tool success rate, hallucination risk, completeness). Fails re-route back to the supervisor |
| **LLM-as-Judge Evaluation** | `evaluation/judge.py` scores final reports on five rubric dimensions (accuracy, completeness, actionability, citation quality, clarity) with a structured scoring prompt |
| **Hard Turn Limits** | `max_supervisor_turns=10`, `max_subagent_turns=3`, `max_guardrail_failures=2` — every cycle decrements a counter, guaranteeing the graph always terminates |
| **Tool Result Immutability** | `state["tool_outputs"]` is append-only within a run — no mutation of prior results, making the execution trace auditable |

---

## Architecture

```
User Request (company + research scope)
          │
          ▼
  ┌───────────────┐
  │  Supervisor   │  ← routes by pending scope, enforces max_turns
  └───────┬───────┘
          │ dispatches one agent per turn
    ┌─────┼──────────────────────┐
    ▼     ▼          ▼           ▼
┌──────┐ ┌──────┐ ┌────────┐ ┌──────────┐
│ Web  │ │ SEC  │ │Patent  │ │Sentiment │
│Rsrch │ │Anlst │ │Scout   │ │Analyst   │
└──┬───┘ └──┬───┘ └───┬────┘ └────┬─────┘
   │        │          │           │
   └────────┴──────────┴───────────┘
                    │
                    ▼
          ┌─────────────────┐
          │  Guardrails Node │  ← scores 4 dimensions, routes back on failure
          └────────┬────────┘
                   │ passes rubric (all dims ≥ 0.7)
                   ▼
          ┌─────────────────┐
          │Report Synthesizer│  ← multi-source synthesis, citation engine
          └────────┬────────┘
                   │
                   ▼
          ┌─────────────────┐
          │ Output + Memory  │  ← pgvector persistence for future runs
          └─────────────────┘
```

---

## Features

- **4 Specialized Research Agents** — Web Researcher (Tavily), SEC Analyst (EDGAR 10-K/10-Q/8-K), Patent Scout (PatentsView API), Sentiment Analyst (news + opinion search)
- **Guardrails with Self-Correction** — LLM-scored reflection node with up to 2 retry cycles before graceful failure
- **Dual-Layer Memory** — In-context distillation + PostgreSQL pgvector long-term persistence
- **Redis Tool Cache** — SHA256-keyed cache with 24h TTL to eliminate redundant API calls across runs
- **FastAPI Async Job Queue** — Non-blocking `POST /research/run` → poll `GET /research/{job_id}` pattern
- **Next.js Search UI** — Dark-themed single-page app with live agent progress, rendered report, and citations table
- **LLM-as-Judge Evaluation** — Structured scoring suite against 5 report quality dimensions with JSON benchmark test cases
- **Sandboxed Python REPL** — Blocked-imports execution environment for data analysis within agent loops
- **Structured Logging** — `structlog` throughout with per-node events, turn counters, and latency tracking

---

## Tech Stack

| Layer | Technology |
|---|---|
| Agent Framework | LangGraph 0.2+ (`StateGraph`, conditional edges, async nodes) |
| LLM Provider | OpenRouter — `nvidia/nemotron-3-super-120b-a12b:free` |
| Web Search | Tavily Search API |
| Financial Data | SEC EDGAR Full-Text Search API |
| Patent Data | PatentsView REST API |
| API Server | FastAPI + Uvicorn (async) |
| Frontend | Next.js 14, Tailwind CSS |
| Long-term Memory | PostgreSQL 16 + pgvector |
| Tool Cache | Redis 7 |
| Validation | Pydantic v2 |
| Logging | structlog |
| Testing | pytest-asyncio, pytest-timeout |

---

## Project Structure

```
market-intel-agent/
├── src/
│   ├── graph/
│   │   ├── state.py             # GlobalAgentState TypedDict — single source of truth
│   │   ├── supervisor.py        # Routing node: dispatches sub-agents, enforces turn limits
│   │   ├── guardrails.py        # Reflection node: 4-dimension LLM scoring
│   │   ├── router.py            # Conditional edge logic
│   │   ├── graph_builder.py     # StateGraph assembly + CLI entry point
│   │   └── nodes/
│   │       ├── web_researcher.py
│   │       ├── sec_analyst.py
│   │       ├── patent_scout.py
│   │       ├── sentiment_analyst.py
│   │       └── report_synthesizer.py
│   ├── tools/
│   │   ├── tavily_search.py     # Web search with Redis cache
│   │   ├── sec_edgar.py         # EDGAR filing fetcher
│   │   ├── patent_api.py        # PatentsView API client
│   │   ├── python_repl.py       # Sandboxed exec environment
│   │   └── vector_store.py      # pgvector read/write helpers
│   ├── memory/
│   │   ├── short_term.py        # In-context distillation at message cap
│   │   └── long_term.py         # pgvector persistence layer
│   ├── api/
│   │   ├── main.py              # FastAPI app
│   │   ├── routes/research.py   # POST /research/run, GET /research/{job_id}
│   │   └── schemas.py           # Pydantic v2 request/response models
│   └── evaluation/
│       ├── judge.py             # LLM-as-judge scorer
│       ├── metrics.py           # Tool accuracy + cost tracking
│       └── benchmarks/test_cases.json
├── frontend/                    # Next.js search UI
├── tests/
│   ├── unit/                    # 14 unit tests
│   └── integration/             # Full graph run with mocked LLM
├── scripts/
│   ├── setup_db.py              # pgvector schema init
│   └── seed_test_data.py
├── docs/
│   ├── architecture.md
│   ├── state_schema.md
│   ├── agent_registry.md
│   └── evaluation_rubrics.md
├── docker-compose.yml           # PostgreSQL + Redis
└── pyproject.toml
```

---

## Quick Start

### Prerequisites

- Python 3.9+
- Node.js 18+
- Docker (for PostgreSQL + Redis)
- [OpenRouter API key](https://openrouter.io) (free tier works)
- [Tavily API key](https://tavily.com) (free tier works)

### 1 — Clone and install

```bash
git clone https://github.com/AnshukmanMJ/market-intel-agent.git
cd market-intel-agent

python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### 2 — Configure environment

```bash
cp .env.example .env
# Edit .env and add your OPENROUTER_API_KEY and TAVILY_API_KEY
```

### 3 — Start infrastructure

```bash
docker-compose up -d
python scripts/setup_db.py
```

### 4 — Run the agent (CLI)

```bash
python -m src.graph.graph_builder \
  --query "Analyze Salesforce competitive position in CRM" \
  --company Salesforce \
  --scope competitors news
```

### 5 — Run the API + UI

```bash
# Terminal 1 — backend
uvicorn src.api.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend && npm install && npm run dev
# → open http://localhost:3000
```

---

## API Reference

### Submit a research job

```http
POST /research/run
Content-Type: application/json

{
  "query": "Analyze OpenAI competitive position in the LLM market",
  "target_company": "OpenAI",
  "research_scope": ["competitors", "news", "patents"]
}
```

Returns `202 Accepted` with a `job_id`.

### Poll for results

```http
GET /research/{job_id}
```

Returns status (`running` | `completed` | `failed`) and, when complete, the full report and citations.

---

## Research Scope Options

| Scope | Agent | Data Sources |
|---|---|---|
| `competitors` | Web Researcher | Tavily web search (3 parallel queries) |
| `financials` | SEC Analyst | EDGAR 10-K, 10-Q, 8-K filings |
| `patents` | Patent Scout | PatentsView REST API |
| `news` | Sentiment Analyst | Tavily news search, sentiment scoring |

---

## Guardrails Rubric

Every agent output is scored before reaching the synthesizer. All four dimensions must individually score ≥ 0.7 to pass:

| Dimension | Description |
|---|---|
| `factual_grounding` | Claims backed by tool outputs? |
| `tool_call_success_rate` | Ratio of successful vs failed tool calls |
| `hallucination_risk` | Inverted risk score (1.0 = no unsupported assertions) |
| `completeness` | Did the agent fully address its assigned sub-task? |

Failing outputs re-route to the supervisor for retry. After 2 failures the run exits with `status: "failed"` rather than producing a hallucinated report.

---

## Evaluation

Run the LLM-as-judge evaluation suite against included benchmark cases (Salesforce, OpenAI, NVIDIA):

```bash
python -m src.evaluation.judge \
  --suite tests/evaluation/benchmarks/test_cases.json
```

Target thresholds:

| Metric | Target |
|---|---|
| Tool selection accuracy | ≥ 90% |
| Report factual grounding | ≥ 85% |
| End-to-end latency (p95) | ≤ 45s |
| Token cost per report | ≤ $0.25 |
| Max turn termination | 100% (never hangs) |

---

## Testing

```bash
pytest tests/unit/ -v          # 14 unit tests — state, routing, guardrails, metrics
pytest tests/integration/ -v   # Full graph run with mocked LLM and tools
```

---

## Configuration

All settings are read from `.env` via `pydantic-settings`:

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | — | OpenRouter API key (required) |
| `TAVILY_API_KEY` | — | Tavily search API key (required) |
| `SUPERVISOR_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Model for routing decisions |
| `SUBAGENT_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Model for research agents |
| `SYNTHESIS_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Model for final report generation |
| `GUARDRAILS_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Model for reflection scoring |
| `MAX_SUPERVISOR_TURNS` | `10` | Hard stop on supervisor routing cycles |
| `MAX_SUBAGENT_TURNS` | `3` | Hard stop per agent |
| `SHORT_TERM_MESSAGE_CAP` | `20` | Triggers in-context distillation |
| `TOOL_CACHE_TTL_SECONDS` | `86400` | Redis cache TTL (24h) |
| `DATABASE_URL` | localhost | PostgreSQL connection string |
| `REDIS_URL` | localhost | Redis connection string |

---

## Demo ScreenShots + Deployment
Project is deployed with render(postgres and redis)+vercel.
Project is live at: https://market-intel-agent-navy.vercel.app/

(Takes a bit of time to fetch for complex queries)

Screenshots for reference:
<img width="1099" height="816" alt="Screenshot 2026-06-13 at 13 02 35" src="https://github.com/user-attachments/assets/efb7f235-2606-4ecc-a6d8-cf2b6ecf96d1" />
<img width="1066" height="665" alt="Screenshot 2026-06-13 at 13 04 25" src="https://github.com/user-attachments/assets/0824db7a-f8f7-476c-8293-e0993547148d" />
<img width="2326" height="1224" alt="Screenshot 2026-06-13 at 13 14 06 - Edited" src="https://github.com/user-attachments/assets/3be00841-883b-4999-948c-ef236b764013" />


---

## License

MIT
