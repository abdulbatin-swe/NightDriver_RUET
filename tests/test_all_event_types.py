"""Comprehensive tests for OpenAPI/Swagger schema and all 15 event types."""

from fastapi.testclient import TestClient

from app.main import create_app


def _customer(cid: str = "C-100") -> dict:
    return {
        "id": cid,
        "segment": "SALARIED",
        "age_band": "26-35",
        "account_age_days": 500,
        "last_active_days": 2,
        "avg_monthly_out": 20000,
        "home_geo": "Dhaka",
    }


def _ts(minute: int) -> str:
    hh = 22 + (minute // 60)
    mm = minute % 60
    return f"2026-12-10T{hh:02d}:{mm:02d}:00+06:00"


def test_openapi_swagger_request_body_and_docs() -> None:
    with TestClient(create_app()) as client:
        docs = client.get("/docs")
        assert docs.status_code == 200
        assert "swagger-ui" in docs.text.lower()

        spec = client.get("/openapi.json")
        assert spec.status_code == 200
        data = spec.json()

        post_decide = data["paths"]["/decide"]["post"]
        assert "requestBody" in post_decide
        req_body = post_decide["requestBody"]
        assert req_body["required"] is True

        app_json = req_body["content"]["application/json"]
        assert "schema" in app_json
        assert "examples" in app_json
        assert "SESSION_START" in app_json["examples"]
        assert "TRANSFER" in app_json["examples"]

        schemas = data["components"]["schemas"]
        assert "DecideEventRequest" in schemas
        union_schema = schemas["DecideEventRequest"]
        assert union_schema["discriminator"]["propertyName"] == "type"
        assert len(union_schema["oneOf"]) == 15

        expected_event_models = {
            "SessionStartEvent",
            "SessionEndEvent",
            "LoginEvent",
            "SimSwapEvent",
            "DeviceChangeEvent",
            "PasswordResetEvent",
            "BeneficiaryAddEvent",
            "TransferEvent",
            "MfsCashoutEvent",
            "CardTxnEvent",
            "BillPayEvent",
            "SalaryCreditEvent",
            "RemittanceInEvent",
            "RulesUpdateEvent",
            "AnalystVerdictEvent",
        }
        assert expected_event_models.issubset(set(schemas.keys()))


def test_all_15_event_types_end_to_end() -> None:
    with TestClient(create_app()) as client:
        sid = "S-ALL-15"
        ack_expected = {
            "decision": "ACK",
            "reason_codes": ["NONE"],
            "matched_rules": [],
            "actions": [],
        }

        # 1. SESSION_START
        r1 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 1,
                "ts": _ts(0),
                "received_at": _ts(0),
                "type": "SESSION_START",
                "config": {
                    "night_start": "2026-12-10T22:00:00+06:00",
                    "night_end": "2026-12-11T04:00:00+06:00",
                    "hold_capacity_per_hour": 5,
                    "gap_timeout_ms": 1500,
                    "accounts": [
                        {"account_id": "A-100", "customer_id": "C-100", "balance": 50000},
                        {"account_id": "A-200", "customer_id": "C-200", "balance": 10000},
                    ],
                    "rules": {
                        "version": "R-1",
                        "default": {"decision": "APPROVE", "reason": "NONE"},
                        "rules": [
                            {
                                "id": "R-HOLD-NEW",
                                "priority": 10,
                                "enabled": True,
                                "text": "If it's a transfer to a payee they have never paid before, then hold it for the analysts as account takeover, and keep checking the rest.",
                            }
                        ],
                    },
                },
            },
        )
        assert r1.status_code == 200
        assert r1.json() == ack_expected

        # 2. LOGIN
        r2 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 2,
                "ts": _ts(1),
                "received_at": _ts(1),
                "type": "LOGIN",
                "customer": _customer(),
                "device_id": "D-1",
                "geo": "Dhaka",
                "success": True,
            },
        )
        assert r2.status_code == 200
        assert r2.json() == ack_expected

        # 3. SIM_SWAP
        r3 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 3,
                "ts": _ts(2),
                "received_at": _ts(2),
                "type": "SIM_SWAP",
                "customer": _customer(),
            },
        )
        assert r3.status_code == 200
        assert r3.json() == ack_expected

        # 4. DEVICE_CHANGE
        r4 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 4,
                "ts": _ts(3),
                "received_at": _ts(3),
                "type": "DEVICE_CHANGE",
                "customer": _customer(),
                "old_device_id": "D-1",
                "new_device_id": "D-2",
            },
        )
        assert r4.status_code == 200
        assert r4.json() == ack_expected

        # 5. PASSWORD_RESET
        r5 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 5,
                "ts": _ts(4),
                "received_at": _ts(4),
                "type": "PASSWORD_RESET",
                "customer": _customer(),
                "device_id": "D-2",
                "method": "SMS_OTP",
            },
        )
        assert r5.status_code == 200
        assert r5.json() == ack_expected

        # 6. BENEFICIARY_ADD
        r6 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 6,
                "ts": _ts(5),
                "received_at": _ts(5),
                "type": "BENEFICIARY_ADD",
                "customer": _customer(),
                "beneficiary": {
                    "account_id": "X-900",
                    "bank": "BRAC Bank",
                    "name": "Vendor",
                },
            },
        )
        assert r6.status_code == 200
        assert r6.json() == ack_expected

        # 7. SALARY_CREDIT (+10000 -> 60000)
        r7 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 7,
                "ts": _ts(6),
                "received_at": _ts(6),
                "type": "SALARY_CREDIT",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 10000,
                "source": "Employer Co",
            },
        )
        assert r7.status_code == 200
        assert r7.json()["decision"] == "APPROVE"
        assert r7.json()["balance_after"] == 60000

        # 8. REMITTANCE_IN (+5000 -> 65000)
        r8 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 8,
                "ts": _ts(7),
                "received_at": _ts(7),
                "type": "REMITTANCE_IN",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 5000,
                "source_country": "AE",
            },
        )
        assert r8.status_code == 200
        assert r8.json()["decision"] == "APPROVE"
        assert r8.json()["balance_after"] == 65000

        # 9. TRANSFER (new payee -> HOLD 15000 -> 50000)
        r9 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 9,
                "ts": _ts(8),
                "received_at": _ts(8),
                "type": "TRANSFER",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 15000,
                "rail": "NPSB",
                "device_id": "D-2",
                "geo": "Dhaka",
                "counterparty": {
                    "account_id": "X-900",
                    "bank": "BRAC Bank",
                    "name": "Vendor",
                    "first_seen": None,
                },
                "memo": "invoice",
            },
        )
        assert r9.status_code == 200
        assert r9.json()["decision"] == "HOLD"
        assert r9.json()["balance_after"] == 50000
        assert r9.json()["facts"] == {"counterparty.is_new": True}

        # 10. MFS_CASHOUT (-4000 -> 46000)
        r10 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 10,
                "ts": _ts(9),
                "received_at": _ts(9),
                "type": "MFS_CASHOUT",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 4000,
                "agent_id": "AG-7",
                "geo": "Dhaka",
            },
        )
        assert r10.status_code == 200
        assert r10.json()["decision"] == "APPROVE"
        assert r10.json()["balance_after"] == 46000

        # 11. CARD_TXN (-2000 -> 44000)
        r11 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 11,
                "ts": _ts(10),
                "received_at": _ts(10),
                "type": "CARD_TXN",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 2000,
                "card_id": "CARD-1",
                "merchant": {"id": "M-1", "category": "GROCERY", "country": "BD"},
                "entry_mode": "POS",
            },
        )
        assert r11.status_code == 200
        assert r11.json()["decision"] == "APPROVE"
        assert r11.json()["balance_after"] == 44000

        # 12. BILL_PAY (-1000 -> 43000)
        r12 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 12,
                "ts": _ts(11),
                "received_at": _ts(11),
                "type": "BILL_PAY",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 1000,
                "biller_category": "ELECTRICITY",
            },
        )
        assert r12.status_code == 200
        assert r12.json()["decision"] == "APPROVE"
        assert r12.json()["balance_after"] == 43000

        # 13. RULES_UPDATE
        r13 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 13,
                "ts": _ts(12),
                "received_at": _ts(12),
                "type": "RULES_UPDATE",
                "rules": {
                    "version": "R-2",
                    "default": {"decision": "APPROVE", "reason": "NONE"},
                    "rules": [
                        {
                            "id": "R-FRAUD",
                            "priority": 10,
                            "enabled": True,
                            "text": "If the bank's analysts have confirmed this payee as a fraudster, then decline it as mule activity, and don't check any further rules.",
                        }
                    ],
                },
            },
        )
        assert r13.status_code == 200
        assert r13.json() == ack_expected

        # 14. ANALYST_VERDICT (FRAUD on seq=9 releases 15000 -> 58000 and marks X-900 confirmed fraud)
        r14 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 14,
                "ts": _ts(13),
                "received_at": _ts(13),
                "type": "ANALYST_VERDICT",
                "ref_seq": 9,
                "verdict": "FRAUD",
            },
        )
        assert r14.status_code == 200
        assert r14.json() == ack_expected

        # Verify release + confirmed_fraud via another TRANSFER to X-900
        r15_check = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 15,
                "ts": _ts(14),
                "received_at": _ts(14),
                "type": "TRANSFER",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 500,
                "rail": "NPSB",
                "device_id": "D-2",
                "geo": "Dhaka",
                "counterparty": {
                    "account_id": "X-900",
                    "bank": "BRAC Bank",
                    "name": "Vendor",
                    "first_seen": None,
                },
            },
        )
        assert r15_check.status_code == 200
        assert r15_check.json()["decision"] == "DECLINE"
        assert r15_check.json()["reason_codes"] == ["MULE_ACTIVITY"]
        assert r15_check.json()["balance_after"] == 58000

        # 15. SESSION_END
        r16 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 16,
                "ts": _ts(15),
                "received_at": _ts(15),
                "type": "SESSION_END",
            },
        )
        assert r16.status_code == 200
        assert r16.json() == ack_expected

        # Idempotent duplicate of seq=9 replays original HOLD response even after RULES_UPDATE & verdict
        dup9 = client.post(
            "/decide",
            json={
                "session_id": sid,
                "seq": 9,
                "ts": _ts(8),
                "received_at": _ts(8),
                "type": "TRANSFER",
                "customer": _customer(),
                "account_id": "A-100",
                "amount": 15000,
                "rail": "NPSB",
                "device_id": "D-2",
                "geo": "Dhaka",
                "counterparty": {
                    "account_id": "X-900",
                    "bank": "BRAC Bank",
                    "name": "Vendor",
                    "first_seen": None,
                },
                "memo": "invoice",
            },
        )
        assert dup9.status_code == 200
        assert dup9.json() == r9.json()


def test_type_specific_validation_errors_across_event_types() -> None:
    with TestClient(create_app()) as client:
        # Start session
        assert (
            client.post(
                "/decide",
                json={
                    "session_id": "S-ERR-TYPES",
                    "seq": 1,
                    "ts": _ts(0),
                    "received_at": _ts(0),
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
                            "rules": [],
                        },
                    },
                },
            ).status_code
            == 200
        )

        # LOGIN missing success -> MISSING_FIELD
        r_login = client.post(
            "/decide",
            json={
                "session_id": "S-ERR-TYPES",
                "seq": 2,
                "ts": _ts(1),
                "received_at": _ts(1),
                "type": "LOGIN",
                "customer": _customer("C-1"),
                "device_id": "D-1",
                "geo": "Dhaka",
            },
        )
        assert r_login.status_code == 400
        assert r_login.json() == {"error": "MISSING_FIELD"}

        # CARD_TXN invalid entry_mode -> INVALID_FIELD
        r_card = client.post(
            "/decide",
            json={
                "session_id": "S-ERR-TYPES",
                "seq": 2,
                "ts": _ts(1),
                "received_at": _ts(1),
                "type": "CARD_TXN",
                "customer": _customer("C-1"),
                "account_id": "A-1",
                "amount": 500,
                "card_id": "CARD-1",
                "merchant": {"id": "M-1", "category": "GROCERY", "country": "BD"},
                "entry_mode": "ATM",
            },
        )
        assert r_card.status_code == 400
        assert r_card.json() == {"error": "INVALID_FIELD"}

        # ANALYST_VERDICT invalid verdict -> INVALID_FIELD
        r_ver = client.post(
            "/decide",
            json={
                "session_id": "S-ERR-TYPES",
                "seq": 2,
                "ts": _ts(1),
                "received_at": _ts(1),
                "type": "ANALYST_VERDICT",
                "ref_seq": 1,
                "verdict": "MAYBE",
            },
        )
        assert r_ver.status_code == 400
        assert r_ver.json() == {"error": "INVALID_FIELD"}

        # DEVICE_CHANGE missing new_device_id -> MISSING_FIELD
        r_dev = client.post(
            "/decide",
            json={
                "session_id": "S-ERR-TYPES",
                "seq": 2,
                "ts": _ts(1),
                "received_at": _ts(1),
                "type": "DEVICE_CHANGE",
                "customer": _customer("C-1"),
                "old_device_id": "D-1",
            },
        )
        assert r_dev.status_code == 400
        assert r_dev.json() == {"error": "MISSING_FIELD"}
