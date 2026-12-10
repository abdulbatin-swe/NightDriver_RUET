from fastapi.testclient import TestClient

from app.main import create_app


def test_hold_capacity_by_dhaka_hour_and_overflow_fallback() -> None:
    with TestClient(create_app()) as client:
        start = {
            "session_id": "S-HOLD",
            "seq": 1,
            "ts": "2026-12-10T22:00:00+06:00",
            "received_at": "2026-12-10T22:00:00+06:00",
            "type": "SESSION_START",
            "config": {
                "night_start": "2026-12-10T22:00:00+06:00",
                "night_end": "2026-12-11T04:00:00+06:00",
                "hold_capacity_per_hour": 1,
                "gap_timeout_ms": 1500,
                "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": 10000}],
                "rules": {
                    "version": "R-1",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [
                        {
                            "id": "R-HOLD",
                            "priority": 10,
                            "enabled": True,
                            "text": "If the amount is 1000 Taka or more, then hold it for the analysts as card testing, and don't check any further rules.",
                        }
                    ],
                },
            },
        }
        assert client.post("/decide", json=start).status_code == 200

        def make_bill(seq: int, ts: str, amount: int = 2000) -> dict:
            return {
                "session_id": "S-HOLD",
                "seq": seq,
                "ts": ts,
                "received_at": ts,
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
                "amount": amount,
                "biller_category": "WATER",
            }

        # seq=2 at 22:10 -> HOLD (uses 1/1 capacity for hour 22), balance 8000
        r2 = client.post("/decide", json=make_bill(2, "2026-12-10T22:10:00+06:00"))
        assert r2.json()["decision"] == "HOLD"
        assert r2.json()["matched_rules"] == ["R-HOLD"]
        assert r2.json()["balance_after"] == 8000

        # Resolve hold via ANALYST_VERDICT -> capacity must NOT come back during hour 22!
        assert client.post(
            "/decide",
            json={
                "session_id": "S-HOLD",
                "seq": 3,
                "ts": "2026-12-10T22:12:00+06:00",
                "received_at": "2026-12-10T22:12:00+06:00",
                "type": "ANALYST_VERDICT",
                "ref_seq": 2,
                "verdict": "FRAUD",
            },
        ).status_code == 200

        # seq=4 at 22:20 -> HOLD turned into APPROVE with HOLD_CAPACITY_EXCEEDED; matched_rules unchanged!
        r4 = client.post("/decide", json=make_bill(4, "2026-12-10T22:20:00+06:00"))
        assert r4.json()["decision"] == "APPROVE"
        assert r4.json()["reason_codes"] == ["HOLD_CAPACITY_EXCEEDED"]
        assert r4.json()["matched_rules"] == ["R-HOLD"]
        assert r4.json()["balance_after"] == 8000  # 10000 (released) - 2000

        # seq=5 at 23:05 (new hour!) -> HOLD succeeds again!
        r5 = client.post("/decide", json=make_bill(5, "2026-12-10T23:05:00+06:00"))
        assert r5.json()["decision"] == "HOLD"
        assert r5.json()["reason_codes"] == ["CARD_TESTING"]
        assert r5.json()["balance_after"] == 6000
