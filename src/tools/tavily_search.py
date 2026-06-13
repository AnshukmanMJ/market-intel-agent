from __future__ import annotations

import hashlib
import json

import structlog

from src.config import settings
from src.graph.state import ToolResult

log = structlog.get_logger()

_cache: dict[str, ToolResult] = {}


def _cache_key(query: str) -> str:
    return hashlib.sha256(f"tavily:{query}".encode()).hexdigest()


async def tavily_search(query: str) -> ToolResult:
    key = _cache_key(query)
    if key in _cache:
        log.debug("tavily_search.cache_hit", query=query)
        return _cache[key]

    try:
        from tavily import AsyncTavilyClient

        client = AsyncTavilyClient(api_key=settings.tavily_api_key)
        response = await client.search(query=query, max_results=5)
        results = response.get("results", [])
        data = [{"title": r.get("title"), "url": r.get("url"), "content": r.get("content", "")[:500]} for r in results]
        result = ToolResult(tool_name="tavily_search", query=query, success=True, data=json.dumps(data))
        _cache[key] = result
        log.info("tavily_search.success", query=query, results=len(data))
        return result
    except Exception as exc:
        log.error("tavily_search.error", query=query, error=str(exc))
        return ToolResult(tool_name="tavily_search", query=query, success=False, error=str(exc))
