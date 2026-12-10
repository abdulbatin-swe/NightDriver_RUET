from fastapi.testclient import TestClient

from app.main import create_app


def _cust(cid: str, account_id: str | None = None) -> dict:
    return {
        "id": cid,
        "segment": "SALARIED",
        "age_band": "26-35",
        "account_age_days": 500,
        "last_active_days": 1,
        "avg_monthly_out": 20000,
        "home_geo": "Dhaka",
    }


def test_money_in_money_out_internal_and_insufficient_funds() -> None:
    with TestClient(create_app()) as client:
        start = {
            "session_id": "S-LED",
            "seq": 1,
            "ts": "2026-12-10T22:00:00+06:00",
            "received_at": "2026-12-10T22:00:00+06:00",
            "type": "SESSION_START",
            "config": {
                "night_start": "2026-12-10T22:00:00+06:00",
                "night_end": "2026-12-11T04:00:00+06:00",
                "hold_capacity_per_hour": 5,
                "gap_timeout_ms": 1500,
                "accounts": [
                    {"account_id": "A-1", "customer_id": "C-1", "balance": 10000},
                    {"account_id": "A-2", "customer_id": "C-2", "balance": 1000},
                ],
                "rules": {
                    "version": "R-1",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [],
                },
            },
        }
        assert client.post("/decide", json=start).status_code == 200

        # SALARY_CREDIT on A-1 -> +5000 = 15000
        sal = {
            "session_id": "S-LED",
            "seq": 2,
            "ts": "2026-12-10T22:05:00+06:00",
            "received_at": "2026-12-10T22:05:00+06:00",
            "type": "SALARY_CREDIT",
            "customer": _cust("C-1"),
            "account_id": "A-1",
            "amount": 5000,
            "source": "ACME Corp",
        }
        r_sal = client.post("/decide", json=sal)
        assert r_sal.status_code == 200
        assert r_sal.json()["decision"] == "APPROVE"
        assert r_sal.json()["balance_after"] == 15000

        # REMITTANCE_IN on A-2 -> +2000 = 3000
        rem = {
            "session_id": "S-LED",
            "seq": 3,
            "ts": "2026-12-10T22:06:00+06:00",
            "received_at": "2026-12-10T22:06:00+06:00",
            "type": "REMITTANCE_IN",
            "customer": _cust("C-2"),
            "account_id": "A-2",
            "amount": 2000,
            "source_country": "AE",
        }
        r_rem = client.post("/decide", json=rem)
        assert r_rem.json()["balance_after"] == 3000

        # Approved INTERNAL transfer A-1 -> A-2 for 4000 credits A-2 immediately!
        tr = {
            "session_id": "S-LED",
            "seq": 4,
            "ts": "2026-12-10T22:07:00+06:00",
            "received_at": "2026-12-10T22:07:00+06:00",
            "type": "TRANSFER",
            "customer": _cust("C-1"),
            "account_id": "A-1",
            "amount": 4000,
            "rail": "INTERNAL",
            "device_id": "D-1",
            "geo": "Dhaka",
            "counterparty": {
                "account_id": "A-2",
                "bank": "Byte City Bank",
                "name": "User 2",
                "first_seen": None,
            },
        }
        r_tr = client.post("/decide", json=tr)
        assert r_tr.json()["decision"] == "APPROVE"
        assert r_tr.json()["balance_after"] == 11000

        # A-2 now has 3000 + 4000 = 7000; bill pay 7000 succeeds -> 0
        bill_ok = {
            "session_id": "S-LED",
            "seq": 5,
            "ts": "2026-12-10T22:08:00+06:00",
            "received_at": "2026-12-10T22:08:00+06:00",
            "type": "BILL_PAY",
            "customer": _cust("C-2"),
            "account_id": "A-2",
            "amount": 7000,
            "biller_category": "ELECTRICITY",
        }
        r_bill = client.post("/decide", json=bill_ok)
        assert r_bill.json()["decision"] == "APPROVE"
        assert r_bill.json()["balance_after"] == 0

        # Insufficient funds on A-2
        bill_fail = dict(bill_ok, seq=6, ts="2026-12-10T22:09:00+06:00", received_at="2026-12-10T22:09:00+06:00", amount=1)
        r_fail = client.post("/decide", json=bill_fail)
        assert r_fail.json()["decision"] == "DECLINE"
        assert r_fail.json()["reason_codes"] == ["INSUFFICIENT_FUNDS"]
        assert r_fail.json()["matched_rules"] == []
        assert r_fail.json()["actions"] == []
        assert r_fail.json()["balance_after"] == 0
