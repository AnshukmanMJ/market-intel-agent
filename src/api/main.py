from __future__ import annotations

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes.health import router as health_router
from src.api.routes.research import router as research_router

log = structlog.get_logger()

app = FastAPI(
    title="Market Intelligence Agent API",
    description="Multi-agent competitive intelligence research system",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(research_router)


@app.on_event("startup")
async def startup() -> None:
    log.info("api.startup", version="0.1.0")
