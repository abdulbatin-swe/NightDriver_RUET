from fastapi.testclient import TestClient

from app.main import create_app


def test_freeze_blocks_money_out_but_allows_money_in() -> None:
    with TestClient(create_app()) as client:
        start = {
            "session_id": "S-FRZ",
            "seq": 1,
            "ts": "2026-12-10T22:00:00+06:00",
            "received_at": "2026-12-10T22:00:00+06:00",
            "type": "SESSION_START",
            "config": {
                "night_start": "2026-12-10T22:00:00+06:00",
                "night_end": "2026-12-11T04:00:00+06:00",
                "hold_capacity_per_hour": 5,
                "gap_timeout_ms": 1500,
                "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": 10000}],
                "rules": {
                    "version": "R-1",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [
                        {
                            "id": "R-FREEZE",
                            "priority": 10,
                            "enabled": True,
                            "text": "If the amount is 5000 Taka or more, then decline it as account takeover, freeze the account, and don't check any further rules.",
                        }
                    ],
                },
            },
        }
        assert client.post("/decide", json=start).status_code == 200

        cust = {
            "id": "C-1",
            "segment": "GENERAL",
            "age_band": "26-35",
            "account_age_days": 100,
            "last_active_days": 1,
            "avg_monthly_out": 5000,
            "home_geo": "Dhaka",
        }

        # Triggers freeze
        r2 = client.post(
            "/decide",
            json={
                "session_id": "S-FRZ",
                "seq": 2,
                "ts": "2026-12-10T22:05:00+06:00",
                "received_at": "2026-12-10T22:05:00+06:00",
                "type": "BILL_PAY",
                "customer": cust,
                "account_id": "A-1",
                "amount": 5000,
                "biller_category": "ELECTRICITY",
            },
        )
        assert r2.json()["decision"] == "DECLINE"
        assert r2.json()["actions"] == [{"type": "FREEZE", "account_id": "A-1"}]
        assert r2.json()["balance_after"] == 10000

        # Subsequent small money-out is declined at step 2 with ACCOUNT_FROZEN
        r3 = client.post(
            "/decide",
            json={
                "session_id": "S-FRZ",
                "seq": 3,
                "ts": "2026-12-10T22:06:00+06:00",
                "received_at": "2026-12-10T22:06:00+06:00",
                "type": "BILL_PAY",
                "customer": cust,
                "account_id": "A-1",
                "amount": 100,
                "biller_category": "ELECTRICITY",
            },
        )
        assert r3.json()["decision"] == "DECLINE"
        assert r3.json()["reason_codes"] == ["ACCOUNT_FROZEN"]
        assert r3.json()["matched_rules"] == []
        assert r3.json()["actions"] == []

        # Money-in still credits frozen account at step 1!
        r4 = client.post(
            "/decide",
            json={
                "session_id": "S-FRZ",
                "seq": 4,
                "ts": "2026-12-10T22:07:00+06:00",
                "received_at": "2026-12-10T22:07:00+06:00",
                "type": "SALARY_CREDIT",
                "customer": cust,
                "account_id": "A-1",
                "amount": 2500,
                "source": "Employer",
            },
        )
        assert r4.json()["decision"] == "APPROVE"
        assert r4.json()["balance_after"] == 12500
