from fastapi.testclient import TestClient

from app.main import create_app


def _cust(cid: str) -> dict:
    return {
        "id": cid,
        "segment": "SALARIED",
        "age_band": "26-35",
        "account_age_days": 400,
        "last_active_days": 1,
        "avg_monthly_out": 20000,
        "home_geo": "Dhaka",
    }


def test_analyst_verdicts_release_capture_internal_credit_and_confirmed_fraud() -> None:
    with TestClient(create_app()) as client:
        start = {
            "session_id": "S-ANA",
            "seq": 1,
            "ts": "2026-12-10T22:00:00+06:00",
            "received_at": "2026-12-10T22:00:00+06:00",
            "type": "SESSION_START",
            "config": {
                "night_start": "2026-12-10T22:00:00+06:00",
                "night_end": "2026-12-11T04:00:00+06:00",
                "hold_capacity_per_hour": 10,
                "gap_timeout_ms": 1500,
                "accounts": [
                    {"account_id": "A-1", "customer_id": "C-1", "balance": 20000},
                    {"account_id": "A-2", "customer_id": "C-2", "balance": 1000},
                ],
                "rules": {
                    "version": "R-1",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [
                        {
                            "id": "R-FRAUD-PAYEE",
                            "priority": 5,
                            "enabled": True,
                            "text": "If the bank's analysts have confirmed this payee as a fraudster, then decline it as mule activity, and don't check any further rules.",
                        },
                        {
                            "id": "R-HOLD-BIG",
                            "priority": 10,
                            "enabled": True,
                            "text": "If the amount is 5000 Taka or more, then hold it for the analysts as account takeover, and keep checking the rest.",
                        },
                    ],
                },
            },
        }
        assert client.post("/decide", json=start).status_code == 200

        # seq=2: INTERNAL transfer A-1 -> A-2 for 5000 -> HOLD (A-1: 15000, A-2 still 1000!)
        tr_int = {
            "session_id": "S-ANA",
            "seq": 2,
            "ts": "2026-12-10T22:05:00+06:00",
            "received_at": "2026-12-10T22:05:00+06:00",
            "type": "TRANSFER",
            "customer": _cust("C-1"),
            "account_id": "A-1",
            "amount": 5000,
            "rail": "INTERNAL",
            "device_id": "D-1",
            "geo": "Dhaka",
            "counterparty": {
                "account_id": "A-2",
                "bank": "Byte City Bank",
                "name": "C2",
                "first_seen": None,
            },
        }
        r2 = client.post("/decide", json=tr_int)
        assert r2.json()["decision"] == "HOLD"
        assert r2.json()["balance_after"] == 15000

        # seq=3: LEGIT verdict on seq=2 -> A-2 gets 5000 (now 6000)
        v_legit = {
            "session_id": "S-ANA",
            "seq": 3,
            "ts": "2026-12-10T22:06:00+06:00",
            "received_at": "2026-12-10T22:06:00+06:00",
            "type": "ANALYST_VERDICT",
            "ref_seq": 2,
            "verdict": "LEGIT",
        }
        assert client.post("/decide", json=v_legit).status_code == 200

        # Confirm A-2 got credited by doing a 4000 bill pay (< 5000 hold threshold) on A-2
        r4 = client.post(
            "/decide",
            json={
                "session_id": "S-ANA",
                "seq": 4,
                "ts": "2026-12-10T22:07:00+06:00",
                "received_at": "2026-12-10T22:07:00+06:00",
                "type": "BILL_PAY",
                "customer": _cust("C-2"),
                "account_id": "A-2",
                "amount": 4000,
                "biller_category": "GAS",
            },
        )
        assert r4.json()["decision"] == "APPROVE"
        assert r4.json()["balance_after"] == 2000

        # seq=5: External transfer A-1 -> X-BAD for 6000 -> HOLD (A-1: 9000)
        tr_ext = {
            "session_id": "S-ANA",
            "seq": 5,
            "ts": "2026-12-10T22:08:00+06:00",
            "received_at": "2026-12-10T22:08:00+06:00",
            "type": "TRANSFER",
            "customer": _cust("C-1"),
            "account_id": "A-1",
            "amount": 6000,
            "rail": "NPSB",
            "device_id": "D-1",
            "geo": "Dhaka",
            "counterparty": {
                "account_id": "X-BAD",
                "bank": "Other Bank",
                "name": "Scammer",
                "first_seen": None,
            },
        }
        r5 = client.post("/decide", json=tr_ext)
        assert r5.json()["decision"] == "HOLD"
        assert r5.json()["balance_after"] == 9000

        # seq=6: FRAUD verdict on seq=5 -> releases 6000 back to A-1 (15000) AND marks X-BAD as confirmed_fraud
        v_fraud = {
            "session_id": "S-ANA",
            "seq": 6,
            "ts": "2026-12-10T22:09:00+06:00",
            "received_at": "2026-12-10T22:09:00+06:00",
            "type": "ANALYST_VERDICT",
            "ref_seq": 5,
            "verdict": "FRAUD",
        }
        assert client.post("/decide", json=v_fraud).status_code == 200

        # seq=7: Unknown/already-resolved ref_seq verdict -> no money effect
        v_noop = dict(v_fraud, seq=7, ts="2026-12-10T22:10:00+06:00", received_at="2026-12-10T22:10:00+06:00", ref_seq=999)
        assert client.post("/decide", json=v_noop).status_code == 200

        # seq=8: New small transfer to X-BAD -> declined by R-FRAUD-PAYEE, A-1 stays at 15000!
        tr_again = dict(
            tr_ext,
            seq=8,
            ts="2026-12-10T22:11:00+06:00",
            received_at="2026-12-10T22:11:00+06:00",
            amount=100,
        )
        r8 = client.post("/decide", json=tr_again)
        assert r8.json()["decision"] == "DECLINE"
        assert r8.json()["matched_rules"] == ["R-FRAUD-PAYEE"]
        assert r8.json()["facts"]["counterparty.confirmed_fraud"] is True
        assert r8.json()["balance_after"] == 15000
