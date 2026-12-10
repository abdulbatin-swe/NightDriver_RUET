import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def _assert_response_matches(seq: int, actual: dict[str, Any], expected: dict[str, Any]) -> None:
    """Compare actual and expected response bodies field by field with diagnostic messages."""
    for key, exp_val in expected.items():
        if key == "explanation":
            assert isinstance(actual.get("explanation"), str) and actual["explanation"], (
                f"seq={seq}: missing or empty explanation"
            )
            continue
        assert key in actual, f"seq={seq}: missing expected field {key!r} in {actual}"
        assert actual[key] == exp_val, (
            f"seq={seq} field {key!r} mismatch: got {actual[key]!r}, expected {exp_val!r}"
        )


def test_night_0_practice_dataset() -> None:
    dataset_path = Path(__file__).resolve().parent.parent / "docs" / "Night_Watch_Night_0.json"
    if not dataset_path.exists():
        dataset_path = Path(__file__).resolve().parent.parent / "Night_Watch_Night_0.json"
    assert dataset_path.exists(), "Night_Watch_Night_0.json not found"

    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    deliveries = data["deliveries"]

    with TestClient(create_app()) as client:
        for idx, delivery in enumerate(deliveries):
            ev = delivery["event"]
            exp_status = delivery["status"]
            exp_body = delivery["body"]
            resp = client.post("/decide", json=ev)
            assert resp.status_code == exp_status, (
                f"Delivery #{idx} (seq={ev['seq']}, type={ev['type']}): "
                f"status {resp.status_code} != {exp_status}, body={resp.text}"
            )
            _assert_response_matches(ev["seq"], resp.json(), exp_body)


@pytest.mark.asyncio
async def test_night_0_async_ooo_wave_concurrent_delivery() -> None:
    """Replay Night 0 sending the OOO wave (seq=4, seq=3) concurrently with stagger."""
    dataset_path = Path(__file__).resolve().parent.parent / "docs" / "Night_Watch_Night_0.json"
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    deliveries = data["deliveries"]

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # seq 1, 2 sequential
        for d in deliveries[:2]:
            r = await client.post("/decide", json=d["event"])
            assert r.status_code == d["status"]
            _assert_response_matches(d["event"]["seq"], r.json(), d["body"])

        # seq 4 arrives before seq 3 (wave="ooo")
        d4, d3 = deliveries[2], deliveries[3]
        assert d4["event"]["seq"] == 4 or d3["event"]["seq"] == 4
        t_first = asyncio.create_task(client.post("/decide", json=deliveries[2]["event"]))
        await asyncio.sleep(0.04)
        t_second = asyncio.create_task(client.post("/decide", json=deliveries[3]["event"]))
        r_first, r_second = await asyncio.gather(t_first, t_second)
        _assert_response_matches(deliveries[2]["event"]["seq"], r_first.json(), deliveries[2]["body"])
        _assert_response_matches(deliveries[3]["event"]["seq"], r_second.json(), deliveries[3]["body"])

        # Remaining deliveries sequential
        for d in deliveries[4:]:
            r = await client.post("/decide", json=d["event"])
            assert r.status_code == d["status"]
            _assert_response_matches(d["event"]["seq"], r.json(), d["body"])


def test_failed_rules_update_preserves_previous_ruleset() -> None:
    with TestClient(create_app()) as client:
        start = {
            "session_id": "S-UPD-FAIL",
            "seq": 1,
            "ts": "2026-12-10T22:00:00+06:00",
            "received_at": "2026-12-10T22:00:00+06:00",
            "type": "SESSION_START",
            "config": {
                "night_start": "2026-12-10T22:00:00+06:00",
                "night_end": "2026-12-11T04:00:00+06:00",
                "hold_capacity_per_hour": 5,
                "gap_timeout_ms": 1500,
                "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": 50000}],
                "rules": {
                    "version": "R-1",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [
                        {
                            "id": "R-ORIG",
                            "priority": 10,
                            "enabled": True,
                            "text": "If the amount is 5000 Taka or more, then decline it as card testing, and don't check any further rules.",
                        }
                    ],
                },
            },
        }
        assert client.post("/decide", json=start).status_code == 200

        bad_update = {
            "session_id": "S-UPD-FAIL",
            "seq": 2,
            "ts": "2026-12-10T22:05:00+06:00",
            "received_at": "2026-12-10T22:05:00+06:00",
            "type": "RULES_UPDATE",
            "rules": {
                "version": "R-BAD",
                "default": {"decision": "APPROVE", "reason": "NONE"},
                "rules": [
                    {
                        "id": "R-BROKEN",
                        "priority": 1,
                        "enabled": True,
                        "text": "invalid unparseable text",
                    }
                ],
            },
        }
        r_bad = client.post("/decide", json=bad_update)
        assert r_bad.status_code == 422
        assert r_bad.json() == {"error": "COMPILATION_FAILED"}

        # Duplicate of failed RULES_UPDATE returns same 422
        assert client.post("/decide", json=bad_update).status_code == 422

        # Original ruleset R-ORIG must still be in force at seq=3!
        r3 = client.post(
            "/decide",
            json={
                "session_id": "S-UPD-FAIL",
                "seq": 3,
                "ts": "2026-12-10T22:06:00+06:00",
                "received_at": "2026-12-10T22:06:00+06:00",
                "type": "BILL_PAY",
                "customer": {
                    "id": "C-1",
                    "segment": "GENERAL",
                    "age_band": "26-35",
                    "account_age_days": 100,
                    "last_active_days": 1,
                    "avg_monthly_out": 5000,
                    "home_geo": "Dhaka",
                },
                "account_id": "A-1",
                "amount": 5000,
                "biller_category": "ELECTRICITY",
            },
        )
        assert r3.status_code == 200
        assert r3.json()["decision"] == "DECLINE"
        assert r3.json()["matched_rules"] == ["R-ORIG"]


@pytest.mark.asyncio
async def test_multiple_concurrent_sessions_isolated_under_load() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        async def run_night(sid: str, opening_balance: int, bill_amount: int) -> dict[str, Any]:
            start_r = await client.post(
                "/decide",
                json={
                    "session_id": sid,
                    "seq": 1,
                    "ts": "2026-12-10T22:00:00+06:00",
                    "received_at": "2026-12-10T22:00:00+06:00",
                    "type": "SESSION_START",
                    "config": {
                        "night_start": "2026-12-10T22:00:00+06:00",
                        "night_end": "2026-12-11T04:00:00+06:00",
                        "hold_capacity_per_hour": 5,
                        "gap_timeout_ms": 200,
                        "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": opening_balance}],
                        "rules": {
                            "version": "R-1",
                            "default": {"decision": "APPROVE", "reason": "NONE"},
                            "rules": [],
                        },
                    },
                },
            )
            assert start_r.status_code == 200

            r2 = await client.post(
                "/decide",
                json={
                    "session_id": sid,
                    "seq": 2,
                    "ts": "2026-12-10T22:05:00+06:00",
                    "received_at": "2026-12-10T22:05:00+06:00",
                    "type": "BILL_PAY",
                    "customer": {
                        "id": "C-1",
                        "segment": "GENERAL",
                        "age_band": "26-35",
                        "account_age_days": 100,
                        "last_active_days": 1,
                        "avg_monthly_out": 5000,
                        "home_geo": "Dhaka",
                    },
                    "account_id": "A-1",
                    "amount": bill_amount,
                    "biller_category": "GAS",
                },
            )
            assert r2.status_code == 200
            return r2.json()

        results = await asyncio.gather(
            run_night("S-M1", 10000, 1000),
            run_night("S-M2", 20000, 3000),
            run_night("S-M3", 30000, 5000),
        )
        assert [r["balance_after"] for r in results] == [9000, 17000, 25000]
