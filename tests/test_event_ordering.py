import asyncio
import httpx
import pytest

from app.main import create_app


def _start_event(session_id: str, gap_timeout_ms: int = 200) -> dict:
    return {
        "session_id": session_id,
        "seq": 1,
        "ts": "2026-12-10T22:00:00+06:00",
        "received_at": "2026-12-10T22:00:00+06:00",
        "type": "SESSION_START",
        "config": {
            "night_start": "2026-12-10T22:00:00+06:00",
            "night_end": "2026-12-11T04:00:00+06:00",
            "hold_capacity_per_hour": 5,
            "gap_timeout_ms": gap_timeout_ms,
            "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": 10000}],
            "rules": {
                "version": "R-1",
                "default": {"decision": "APPROVE", "reason": "NONE"},
                "rules": [],
            },
        },
    }


def _bill_pay(session_id: str, seq: int, minute: int, amount: int, received_at: str | None = None) -> dict:
    ts = f"2026-12-10T22:{minute:02d}:00+06:00"
    return {
        "session_id": session_id,
        "seq": seq,
        "ts": ts,
        "received_at": received_at or ts,
        "type": "BILL_PAY",
        "customer": {
            "id": "C-1",
            "segment": "GENERAL",
            "age_band": "26-35",
            "account_age_days": 200,
            "last_active_days": 1,
            "avg_monthly_out": 5000,
            "home_geo": "Dhaka",
        },
        "account_id": "A-1",
        "amount": amount,
        "biller_category": "ELECTRICITY",
    }


@pytest.mark.asyncio
async def test_out_of_order_wave_executes_in_seq_order_ignoring_received_at() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.post("/decide", json=_start_event("S-OOO", gap_timeout_ms=500))).status_code == 200

        # Send seq=3 (7000) and seq=2 (4000) concurrently, seq=3 arrives first.
        # Note received_at on seq=2 is later than seq=3 to ensure received_at is ignored!
        ev3 = _bill_pay("S-OOO", seq=3, minute=10, amount=7000, received_at="2026-12-10T22:10:01+06:00")
        ev2 = _bill_pay("S-OOO", seq=2, minute=5, amount=4000, received_at="2026-12-10T22:15:00+06:00")

        task3 = asyncio.create_task(client.post("/decide", json=ev3))
        await asyncio.sleep(0.05)
        task2 = asyncio.create_task(client.post("/decide", json=ev2))

        r2, r3 = await asyncio.gather(task2, task3)
        assert r2.status_code == 200
        assert r3.status_code == 200
        # seq=2 runs first: 10000 - 4000 = 6000
        assert r2.json()["decision"] == "APPROVE"
        assert r2.json()["balance_after"] == 6000
        # seq=3 runs second: 6000 < 7000 -> INSUFFICIENT_FUNDS
        assert r3.json()["decision"] == "DECLINE"
        assert r3.json()["reason_codes"] == ["INSUFFICIENT_FUNDS"]
        assert r3.json()["balance_after"] == 6000


@pytest.mark.asyncio
async def test_gap_timeout_and_stale_seq_on_late_arrival() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.post("/decide", json=_start_event("S-GAP", gap_timeout_ms=150))).status_code == 200

        # seq=2 is dropped; seq=3 arrives and waits for gap timeout
        ev3 = _bill_pay("S-GAP", seq=3, minute=10, amount=2500)
        r3 = await client.post("/decide", json=ev3)
        assert r3.status_code == 200
        assert r3.json()["decision"] == "APPROVE"
        assert r3.json()["balance_after"] == 7500

        # Late copy of dropped seq=2 arrives -> 409 STALE_SEQ
        ev2_late = _bill_pay("S-GAP", seq=2, minute=5, amount=1000)
        r2 = await client.post("/decide", json=ev2_late)
        assert r2.status_code == 409
        assert r2.json() == {"error": "STALE_SEQ"}


@pytest.mark.asyncio
async def test_concurrent_rush_hour_never_overdraws_balance() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.post("/decide", json=_start_event("S-RUSH", gap_timeout_ms=400))).status_code == 200

        # 10 concurrent bills of 2500 each against 10000 balance -> exactly 4 APPROVE, 6 INSUFFICIENT_FUNDS
        events = [_bill_pay("S-RUSH", seq=i, minute=i, amount=2500) for i in range(2, 12)]
        # Send in reversed order with tiny stagger to stress concurrency + ordering
        tasks = [asyncio.create_task(client.post("/decide", json=ev)) for ev in reversed(events)]
        responses = await asyncio.gather(*tasks)

        approved = [r.json() for r in responses if r.json()["decision"] == "APPROVE"]
        declined = [r.json() for r in responses if r.json()["decision"] == "DECLINE"]
        assert len(approved) == 4
        assert len(declined) == 6
        assert all(d["reason_codes"] == ["INSUFFICIENT_FUNDS"] for d in declined)
        assert min(a["balance_after"] for a in approved) == 0


@pytest.mark.asyncio
async def test_consecutive_gap_waves_rearm_timer_cleanly() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.post("/decide", json=_start_event("S-REARM", gap_timeout_ms=120))).status_code == 200

        # Wave 1: seq=3 arrives before seq=2, then seq=2 resolves it
        t3 = asyncio.create_task(client.post("/decide", json=_bill_pay("S-REARM", seq=3, minute=3, amount=1000)))
        await asyncio.sleep(0.01)
        r2 = await client.post("/decide", json=_bill_pay("S-REARM", seq=2, minute=2, amount=1000))
        r3 = await t3
        assert r2.status_code == 200
        assert r3.status_code == 200

        # Wave 2 immediately after: seq=4 is dropped, seq=5 waits and resolves after gap timeout
        r5 = await client.post("/decide", json=_bill_pay("S-REARM", seq=5, minute=5, amount=1000))
        assert r5.status_code == 200
        assert r5.json()["balance_after"] == 7000

