from __future__ import annotations

import hashlib
import json

import httpx
import structlog

from src.graph.state import ToolResult

log = structlog.get_logger()

PATENTS_API_URL = "https://api.patentsview.org/patents/query"

_cache: dict[str, ToolResult] = {}


def _cache_key(query: str) -> str:
    return hashlib.sha256(f"patent:{query}".encode()).hexdigest()


async def search_patents(query: str) -> ToolResult:
    key = _cache_key(query)
    if key in _cache:
        log.debug("patent_api.cache_hit", query=query)
        return _cache[key]

    try:
        company = query.split("assignee:")[-1].split(" ")[0] if "assignee:" in query else query.split(" ")[0]
        payload = {
            "q": {"_contains": {"assignee_organization": company}},
            "f": ["patent_number", "patent_title", "patent_date", "patent_abstract"],
            "o": {"per_page": 5, "sort": [{"patent_date": "desc"}]},
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(PATENTS_API_URL, json=payload)
            response.raise_for_status()
            data = response.json()

        patents = data.get("patents") or []
        simplified = [
            {
                "number": p.get("patent_number"),
                "title": p.get("patent_title"),
                "date": p.get("patent_date"),
                "abstract": (p.get("patent_abstract") or "")[:300],
            }
            for p in patents[:5]
        ]

        result = ToolResult(
            tool_name="patent_api",
            query=query,
            success=True,
            data=json.dumps(simplified),
        )
        _cache[key] = result
        log.info("patent_api.success", query=query, count=len(simplified))
        return result
    except Exception as exc:
        log.error("patent_api.error", query=query, error=str(exc))
        return ToolResult(tool_name="patent_api", query=query, success=False, error=str(exc))
