from fastapi.testclient import TestClient

from app.main import create_app


def _start_payload(session_id: str = "S-VAL") -> dict:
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
                "rules": [],
            },
        },
    }


def test_malformed_json_and_non_object() -> None:
    with TestClient(create_app()) as client:
        r1 = client.post("/decide", content=b"{not json", headers={"Content-Type": "application/json"})
        assert r1.status_code == 400
        assert r1.json() == {"error": "MALFORMED_JSON"}

        r2 = client.post("/decide", json=[1, 2, 3])
        assert r2.status_code == 400
        assert r2.json() == {"error": "MALFORMED_JSON"}


def test_missing_field_and_null_required_field() -> None:
    with TestClient(create_app()) as client:
        p1 = _start_payload()
        del p1["seq"]
        r1 = client.post("/decide", json=p1)
        assert r1.status_code == 400
        assert r1.json() == {"error": "MISSING_FIELD"}

        p2 = _start_payload()
        p2["ts"] = None
        r2 = client.post("/decide", json=p2)
        assert r2.status_code == 400
        assert r2.json() == {"error": "MISSING_FIELD"}


def test_unknown_type_and_unknown_session() -> None:
    with TestClient(create_app()) as client:
        p1 = _start_payload()
        p1["type"] = "MAGIC_EVENT"
        r1 = client.post("/decide", json=p1)
        assert r1.status_code == 400
        assert r1.json() == {"error": "UNKNOWN_TYPE"}

        r2 = client.post(
            "/decide",
            json={
                "session_id": "NO-SUCH-SESSION",
                "seq": 2,
                "ts": "2026-12-10T22:05:00+06:00",
                "received_at": "2026-12-10T22:05:00+06:00",
                "type": "SIM_SWAP",
                "customer": {
                    "id": "C-1",
                    "segment": "SALARIED",
                    "age_band": "26-35",
                    "account_age_days": 100,
                    "last_active_days": 1,
                    "avg_monthly_out": 10000,
                    "home_geo": "Dhaka",
                },
            },
        )
        assert r2.status_code == 400
        assert r2.json() == {"error": "UNKNOWN_SESSION"}


def test_invalid_fields_and_unknown_account_and_extra_fields_ignored() -> None:
    with TestClient(create_app()) as client:
        start = _start_payload("S-VAL2")
        start["extra_ignored"] = {"nested": [1, 2]}
        assert client.post("/decide", json=start).status_code == 200

        base_transfer = {
            "session_id": "S-VAL2",
            "seq": 2,
            "ts": "2026-12-10T22:10:00+06:00",
            "received_at": "2026-12-10T22:10:01+06:00",
            "type": "TRANSFER",
            "customer": {
                "id": "C-1",
                "segment": "SALARIED",
                "age_band": "26-35",
                "account_age_days": 100,
                "last_active_days": 1,
                "avg_monthly_out": 10000,
                "home_geo": "Dhaka",
            },
            "account_id": "A-1",
            "amount": 1000,
            "rail": "NPSB",
            "device_id": "D-1",
            "geo": "Dhaka",
            "counterparty": {
                "account_id": "X-1",
                "bank": "City Bank",
                "name": "Alice",
                "first_seen": None,
            },
            "unknown_extra_field": "ignored",
        }

        # Non-positive amount
        bad_amt = dict(base_transfer, amount=0)
        assert client.post("/decide", json=bad_amt).json() == {"error": "INVALID_FIELD"}

        # Bool amount
        bool_amt = dict(base_transfer, amount=True)
        assert client.post("/decide", json=bool_amt).json() == {"error": "INVALID_FIELD"}

        # Unknown rail
        bad_rail = dict(base_transfer, rail="SWIFT")
        assert client.post("/decide", json=bad_rail).json() == {"error": "INVALID_FIELD"}

        # Malformed timestamp
        bad_ts = dict(base_transfer, ts="2026-12-10 22:10:00")
        assert client.post("/decide", json=bad_ts).json() == {"error": "INVALID_FIELD"}

        # Missing counterparty.first_seen key
        bad_cp = dict(base_transfer)
        bad_cp["counterparty"] = {"account_id": "X-1", "bank": "City", "name": "Alice"}
        assert client.post("/decide", json=bad_cp).json() == {"error": "MISSING_FIELD"}

        # Unknown source account
        unk_acc = dict(base_transfer, account_id="A-999")
        r_acc = client.post("/decide", json=unk_acc)
        assert r_acc.status_code == 400
        assert r_acc.json() == {"error": "UNKNOWN_ACCOUNT"}

        # Unknown INTERNAL counterparty account
        unk_int = dict(base_transfer, rail="INTERNAL")
        unk_int["counterparty"] = {
            "account_id": "A-999",
            "bank": "Byte City Bank",
            "name": "Bob",
            "first_seen": None,
        }
        r_int = client.post("/decide", json=unk_int)
        assert r_int.status_code == 400
        assert r_int.json() == {"error": "UNKNOWN_ACCOUNT"}

        # Invalid 400s did NOT consume seq=2 -> valid seq=2 now succeeds!
        ok_resp = client.post("/decide", json=base_transfer)
        assert ok_resp.status_code == 200
        assert ok_resp.json()["decision"] == "APPROVE"
        assert ok_resp.json()["balance_after"] == 49000
