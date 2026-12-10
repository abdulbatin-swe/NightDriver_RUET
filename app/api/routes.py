"""HTTP endpoints for NIGHT WATCH: GET /health and POST /decide."""

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.api.dependencies import get_event_processor
from app.core.event_processor import EventProcessor

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    """Readiness probe endpoint."""
    return {"status": "ok"}


@router.post("/decide")
async def decide(
    request: Request,
    processor: EventProcessor = Depends(get_event_processor),
) -> JSONResponse:
    """Process one Night Watch event synchronously."""
    raw_bytes = await request.body()
    try:
        payload: Any = json.loads(raw_bytes)
    except Exception:
        return JSONResponse(status_code=400, content={"error": "MALFORMED_JSON"})

    status_code, body = await processor.process_raw(payload)
    return JSONResponse(status_code=status_code, content=body)
