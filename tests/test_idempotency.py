from fastapi.testclient import TestClient

from app.main import create_app


def _start_payload(session_id: str = "S-IDEM", text: str | None = None) -> dict:
    rules = []
    if text is not None:
        rules.append({"id": "R-1", "priority": 10, "enabled": True, "text": text})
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
            "gap_timeout_ms": 1500,
            "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": 50000}],
            "rules": {
                "version": "R-1",
                "default": {"decision": "APPROVE", "reason": "NONE"},
                "rules": rules,
            },
        },
    }


def test_duplicate_replays_original_response_even_after_rules_update() -> None:
    with TestClient(create_app()) as client:
        assert client.post("/decide", json=_start_payload()).status_code == 200

        bill = {
            "session_id": "S-IDEM",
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
                "avg_monthly_out": 10000,
                "home_geo": "Dhaka",
            },
            "account_id": "A-1",
            "amount": 1000,
            "biller_category": "ELECTRICITY",
        }
        first = client.post("/decide", json=bill)
        assert first.status_code == 200
        assert first.json()["decision"] == "APPROVE"
        assert first.json()["balance_after"] == 49000

        # Replace ruleset with a rule that would decline everything
        upd = {
            "session_id": "S-IDEM",
            "seq": 3,
            "ts": "2026-12-10T22:06:00+06:00",
            "received_at": "2026-12-10T22:06:00+06:00",
            "type": "RULES_UPDATE",
            "rules": {
                "version": "R-2",
                "default": {"decision": "DECLINE", "reason": "ACCOUNT_TAKEOVER"},
                "rules": [],
            },
        }
        assert client.post("/decide", json=upd).status_code == 200

        # Duplicate of seq=2 must replay original response (balance_after=49000, APPROVE)
        dup = client.post("/decide", json=bill)
        assert dup.status_code == 200
        assert dup.json() == first.json()

        # Different payload for seq=2 -> 409 PAYLOAD_MISMATCH
        mismatch = dict(bill, amount=2000)
        mm = client.post("/decide", json=mismatch)
        assert mm.status_code == 409
        assert mm.json() == {"error": "PAYLOAD_MISMATCH"}


def test_failed_compilation_takes_seq_and_replays_422() -> None:
    with TestClient(create_app()) as client:
        bad_start = _start_payload("S-422", text="gibberish rule text without stop or outcome")
        r1 = client.post("/decide", json=bad_start)
        assert r1.status_code == 422
        assert r1.json() == {"error": "COMPILATION_FAILED"}

        # Duplicate gets same 422
        r2 = client.post("/decide", json=bad_start)
        assert r2.status_code == 422
        assert r2.json() == {"error": "COMPILATION_FAILED"}

        # Night still exists with empty rules -> bill pay at seq=2 uses default APPROVE
        bill = {
            "session_id": "S-422",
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
                "avg_monthly_out": 10000,
                "home_geo": "Dhaka",
            },
            "account_id": "A-1",
            "amount": 1000,
            "biller_category": "ELECTRICITY",
        }
        r3 = client.post("/decide", json=bill)
        assert r3.status_code == 200
        assert r3.json()["decision"] == "APPROVE"
        assert r3.json()["balance_after"] == 49000
