"""HTTP endpoints for NIGHT WATCH: GET /health and POST /decide."""

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.api.dependencies import get_event_processor
from app.api.homepage import render_homepage_html
from app.core.event_processor import EventProcessor
from app.models.responses import DecideResponse, ErrorResponse

router = APIRouter()

DECIDE_OPENAPI_EXAMPLES: dict[str, dict[str, Any]] = {
    "SESSION_START": {
        "summary": "1. Initialize night session (seq=1)",
        "value": {
            "session_id": "S-DEMO-01",
            "seq": 1,
            "ts": "2026-12-10T22:30:00+06:00",
            "received_at": "2026-12-10T22:30:00+06:00",
            "type": "SESSION_START",
            "config": {
                "night_start": "2026-12-10T22:30:00+06:00",
                "night_end": "2026-12-11T04:00:00+06:00",
                "hold_capacity_per_hour": 5,
                "gap_timeout_ms": 1500,
                "accounts": [
                    {"account_id": "A-113", "customer_id": "C-113", "balance": 80000}
                ],
                "rules": {
                    "version": "R-1",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [
                        {
                            "id": "R-ATO-01",
                            "priority": 10,
                            "enabled": True,
                            "text": "If the customer's SIM was swapped 60 minutes ago or less, then hold it for the analysts as an account takeover, and keep checking the rest.",
                        }
                    ],
                },
            },
        },
    },
    "TRANSFER": {
        "summary": "2. Money-out transfer event",
        "value": {
            "session_id": "S-DEMO-01",
            "seq": 2,
            "ts": "2026-12-10T22:35:00+06:00",
            "received_at": "2026-12-10T22:35:01+06:00",
            "type": "TRANSFER",
            "customer": {
                "id": "C-113",
                "segment": "SALARIED",
                "age_band": "26-35",
                "account_age_days": 1460,
                "last_active_days": 1,
                "avg_monthly_out": 30000,
                "home_geo": "Rajshahi",
            },
            "account_id": "A-113",
            "amount": 15000,
            "rail": "NPSB",
            "device_id": "D-ff02",
            "geo": "Dhaka",
            "counterparty": {
                "account_id": "X-771",
                "bank": "Eastern Bank",
                "name": "Rakib Traders",
                "first_seen": None,
            },
            "memo": "invest bonus",
        },
    },
    "LOGIN": {
        "summary": "3. Customer login event",
        "value": {
            "session_id": "S-DEMO-01",
            "seq": 3,
            "ts": "2026-12-10T22:40:00+06:00",
            "received_at": "2026-12-10T22:40:01+06:00",
            "type": "LOGIN",
            "customer": {
                "id": "C-113",
                "segment": "SALARIED",
                "age_band": "26-35",
                "account_age_days": 1460,
                "last_active_days": 1,
                "avg_monthly_out": 30000,
                "home_geo": "Rajshahi",
            },
            "device_id": "D-ff02",
            "geo": "Dhaka",
            "success": False,
        },
    },
    "SESSION_END": {
        "summary": "4. Close night session",
        "value": {
            "session_id": "S-DEMO-01",
            "seq": 4,
            "ts": "2026-12-10T23:30:00+06:00",
            "received_at": "2026-12-10T23:30:00+06:00",
            "type": "SESSION_END",
        },
    },
}


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def homepage() -> HTMLResponse:
    """Serve the NIGHT WATCH project homepage."""
    return HTMLResponse(content=render_homepage_html(), status_code=200)


@router.get("/health")
async def health() -> dict[str, str]:
    """Readiness probe endpoint."""
    return {"status": "ok"}


@router.post(
    "/decide",
    response_model=DecideResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Malformed JSON or validation error"},
        409: {"model": ErrorResponse, "description": "PAYLOAD_MISMATCH or STALE_SEQ"},
        422: {"model": ErrorResponse, "description": "COMPILATION_FAILED"},
    },
)
async def decide(
    request: Request,
    processor: EventProcessor = Depends(get_event_processor),
) -> JSONResponse:
    """Process one Night Watch event synchronously.

    Accepts any of the 15 Night Watch event types (SESSION_START, SESSION_END, LOGIN,
    SIM_SWAP, DEVICE_CHANGE, PASSWORD_RESET, BENEFICIARY_ADD, TRANSFER, MFS_CASHOUT,
    CARD_TXN, BILL_PAY, SALARY_CREDIT, REMITTANCE_IN, RULES_UPDATE, ANALYST_VERDICT).
    """
    raw_bytes = await request.body()
    try:
        payload: Any = json.loads(raw_bytes)
    except Exception:
        return JSONResponse(status_code=400, content={"error": "MALFORMED_JSON"})

    status_code, body = await processor.process_raw(payload)
    return JSONResponse(status_code=status_code, content=body)
