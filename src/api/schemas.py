from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=10, max_length=500)
    target_company: str = Field(..., min_length=2, max_length=100)
    research_scope: List[Literal["financials", "patents", "news", "competitors"]] = Field(
        default=["financials", "patents", "news", "competitors"]
    )

    @model_validator(mode="after")
    def scope_not_empty(self) -> "ResearchRequest":
        if not self.research_scope:
            raise ValueError("research_scope must contain at least one item")
        return self


class CitationResponse(BaseModel):
    source: str
    url: Optional[str] = None
    excerpt: str
    agent_name: str


class ResearchJobResponse(BaseModel):
    job_id: str
    status: Literal["running", "completed", "failed", "max_turns_exceeded"]
    final_report: Optional[str] = None
    citations: List[CitationResponse] = []
    estimated_cost_usd: float = 0.0
    latency_ms: int = 0
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"
