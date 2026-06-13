from __future__ import annotations

import hashlib
import json

import httpx
import structlog

from src.graph.state import ToolResult

log = structlog.get_logger()

EDGAR_BASE_URL = "https://efts.sec.gov/LATEST/search-index"
EDGAR_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index?q={query}&dateRange=custom&startdt=2023-01-01&forms={form}"
EDGAR_FULL_TEXT_URL = "https://efts.sec.gov/LATEST/search-index?q=%22{company}%22&forms={form}&dateRange=custom&startdt=2023-01-01"

_cache: dict[str, ToolResult] = {}


def _cache_key(company: str, filing_type: str) -> str:
    return hashlib.sha256(f"sec:{company}:{filing_type}".encode()).hexdigest()


async def fetch_sec_filings(company: str, filing_type: str) -> ToolResult:
    key = _cache_key(company, filing_type)
    if key in _cache:
        log.debug("sec_edgar.cache_hit", company=company, filing_type=filing_type)
        return _cache[key]

    try:
        url = f"https://efts.sec.gov/LATEST/search-index?q=%22{company}%22&forms={filing_type}&dateRange=custom&startdt=2023-01-01"
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers={"User-Agent": "MarketIntelAgent research@example.com"})
            response.raise_for_status()
            data = response.json()

        hits = data.get("hits", {}).get("hits", [])[:3]
        filings = [
            {
                "accession": h.get("_id"),
                "company": h.get("_source", {}).get("entity_name"),
                "filed": h.get("_source", {}).get("file_date"),
                "description": h.get("_source", {}).get("period_of_report"),
            }
            for h in hits
        ]

        result = ToolResult(
            tool_name="sec_edgar",
            query=f"{company} {filing_type}",
            success=True,
            data=json.dumps(filings),
        )
        _cache[key] = result
        log.info("sec_edgar.success", company=company, filing_type=filing_type, count=len(filings))
        return result
    except Exception as exc:
        log.error("sec_edgar.error", company=company, filing_type=filing_type, error=str(exc))
        return ToolResult(
            tool_name="sec_edgar",
            query=f"{company} {filing_type}",
            success=False,
            error=str(exc),
        )
