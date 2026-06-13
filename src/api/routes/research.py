from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException

from src.api.schemas import CitationResponse, ResearchJobResponse, ResearchRequest
from src.graph.graph_builder import run_query
from src.graph.state import GlobalAgentState

log = structlog.get_logger()
router = APIRouter()

_jobs: dict[str, dict[str, Any]] = {}


async def _run_job(job_id: str, request: ResearchRequest) -> None:
    start = time.time()
    try:
        result: GlobalAgentState = await run_query(
            query=request.query,
            target_company=request.target_company,
            research_scope=list(request.research_scope),
        )
        elapsed_ms = int((time.time() - start) * 1000)
        _jobs[job_id] = {
            "status": result["status"],
            "final_report": result.get("final_report"),
            "citations": [
                CitationResponse(
                    source=c.source,
                    url=c.url,
                    excerpt=c.excerpt,
                    agent_name=c.agent_name,
                )
                for c in result.get("citations", [])
            ],
            "estimated_cost_usd": result["run_metadata"].estimated_cost_usd,
            "latency_ms": elapsed_ms,
        }
    except Exception as exc:
        log.error("research.job_error", job_id=job_id, error=str(exc))
        _jobs[job_id] = {"status": "failed", "error": str(exc)}


@router.post("/research/run", response_model=ResearchJobResponse, status_code=202)
async def run_research(request: ResearchRequest, background_tasks: BackgroundTasks) -> ResearchJobResponse:
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "running"}
    background_tasks.add_task(_run_job, job_id, request)
    log.info("research.job_submitted", job_id=job_id, target=request.target_company)
    return ResearchJobResponse(job_id=job_id, status="running")


@router.get("/research/{job_id}", response_model=ResearchJobResponse)
async def get_research(job_id: str) -> ResearchJobResponse:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return ResearchJobResponse(job_id=job_id, **job)
