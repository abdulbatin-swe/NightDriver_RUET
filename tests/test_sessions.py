from fastapi.testclient import TestClient

from app.main import create_app


def _start(session_id: str, balance: int, rule_text: str | None = None) -> dict:
    rules = []
    if rule_text:
        rules.append({"id": "R-1", "priority": 10, "enabled": True, "text": rule_text})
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
            "accounts": [{"account_id": "A-1", "customer_id": "C-1", "balance": balance}],
            "rules": {
                "version": "R-1",
                "default": {"decision": "APPROVE", "reason": "NONE"},
                "rules": rules,
            },
        },
    }


def test_sessions_are_completely_isolated() -> None:
    with TestClient(create_app()) as client:
        assert client.post(
            "/decide",
            json=_start(
                "S-A",
                balance=50000,
                rule_text="If the customer's SIM was swapped 60 minutes ago or less, then decline it as an account takeover, freeze the account, and don't check any further rules.",
            ),
        ).status_code == 200
        assert client.post("/decide", json=_start("S-B", balance=20000)).status_code == 200

        # SIM_SWAP in S-A only
        assert client.post(
            "/decide",
            json={
                "session_id": "S-A",
                "seq": 2,
                "ts": "2026-12-10T22:05:00+06:00",
                "received_at": "2026-12-10T22:05:00+06:00",
                "type": "SIM_SWAP",
                "customer": {
                    "id": "C-1",
                    "segment": "GENERAL",
                    "age_band": "26-35",
                    "account_age_days": 100,
                    "last_active_days": 1,
                    "avg_monthly_out": 5000,
                    "home_geo": "Dhaka",
                },
            },
        ).status_code == 200

        # Bill pay in S-B must NOT see S-A's SIM swap, freeze, rules, or balance
        bill_b = {
            "session_id": "S-B",
            "seq": 2,
            "ts": "2026-12-10T22:10:00+06:00",
            "received_at": "2026-12-10T22:10:00+06:00",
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
            "biller_category": "GAS",
        }
        rb = client.post("/decide", json=bill_b)
        assert rb.status_code == 200
        assert rb.json()["decision"] == "APPROVE"
        assert rb.json()["balance_after"] == 15000

        # Bill pay in S-A must be declined and frozen
        bill_a = dict(bill_b, session_id="S-A", seq=3)
        ra = client.post("/decide", json=bill_a)
        assert ra.status_code == 200
        assert ra.json()["decision"] == "DECLINE"
        assert ra.json()["actions"] == [{"type": "FREEZE", "account_id": "A-1"}]
        assert ra.json()["facts"] == {"f.mins_since_sim_swap": 5}

        # SESSION_END in S-A
        end_a = {
            "session_id": "S-A",
            "seq": 4,
            "ts": "2026-12-10T23:00:00+06:00",
            "received_at": "2026-12-10T23:00:00+06:00",
            "type": "SESSION_END",
        }
        re_a = client.post("/decide", json=end_a)
        assert re_a.status_code == 200
        assert re_a.json() == {
            "decision": "ACK",
            "reason_codes": ["NONE"],
            "matched_rules": [],
            "actions": [],
        }
