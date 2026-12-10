from datetime import date, datetime, timedelta

from app.features.feature_engine import compute_facts_for_event
from app.features.feature_registry import BUILTIN_FACT_NAMES, FEATURE_REGISTRY
from app.features.history_manager import record_event_in_history
from app.models.events import EventType, ValidatedEvent
from app.models.rules import CompiledRuleset, Decision, ReasonCode
from app.models.session import AccountState, SessionState
from app.utils.json_utils import canonicalize_payload
from app.utils.timestamps import DHAKA_TZ, parse_date_yyyy_mm_dd, parse_dhaka_timestamp


def _make_session() -> SessionState:
    return SessionState(
        session_id="S-FEAT",
        night_start=parse_dhaka_timestamp("2026-12-10T22:00:00+06:00"),
        night_end=parse_dhaka_timestamp("2026-12-11T04:00:00+06:00"),
        hold_capacity_per_hour=5,
        gap_timeout_ms=1500,
        ruleset=CompiledRuleset("R-1", Decision.APPROVE, ReasonCode.NONE, ()),
        accounts={
            "A-1": AccountState("A-1", "C-1", 100000),
            "A-2": AccountState("A-2", "C-2", 50000),
        },
    )


def _cust(cid: str = "C-1", home_geo: str = "Dhaka", avg_out: int = 30000) -> dict:
    return {
        "id": cid,
        "segment": "SALARIED",
        "age_band": "26-35",
        "account_age_days": 500,
        "last_active_days": 1,
        "avg_monthly_out": avg_out,
        "home_geo": home_geo,
    }


def _ev(seq: int, ts_str: str, etype: str, **extra: object) -> ValidatedEvent:
    raw = {
        "session_id": "S-FEAT",
        "seq": seq,
        "ts": ts_str,
        "received_at": ts_str,
        "type": etype,
        **extra,
    }
    first_seen = None
    if etype == "TRANSFER":
        fs = raw["counterparty"]["first_seen"]
        if fs is not None:
            first_seen = parse_date_yyyy_mm_dd(fs)
    return ValidatedEvent(
        session_id="S-FEAT",
        seq=seq,
        type=EventType(etype),
        ts=parse_dhaka_timestamp(ts_str),
        received_at=parse_dhaka_timestamp(ts_str),
        raw=raw,
        canonical_payload=canonicalize_payload(raw),
        parsed_first_seen=first_seen,
    )


def test_registry_completeness_count() -> None:
    assert len(BUILTIN_FACT_NAMES) == 8
    assert len(FEATURE_REGISTRY) == 49


def test_builtin_facts_and_missing_applicability() -> None:
    session = _make_session()
    session.confirmed_fraud_payees.add("X-BAD")

    ben = _ev(
        2,
        "2026-12-10T22:10:00+06:00",
        "BENEFICIARY_ADD",
        customer=_cust(),
        beneficiary={"account_id": "X-BAD", "bank": "EBL", "name": "Bad"},
    )
    record_event_in_history(session, ben)

    tr = _ev(
        3,
        "2026-12-10T22:25:45+06:00",
        "TRANSFER",
        customer=_cust(avg_out=0),
        account_id="A-1",
        amount=250,
        rail="NPSB",
        device_id="D-1",
        geo="Dhaka",
        counterparty={"account_id": "X-BAD", "bank": "EBL", "name": "Bad", "first_seen": "2026-12-08"},
        memo=None,
    )
    _, resp = compute_facts_for_event(session, tr, BUILTIN_FACT_NAMES)
    assert resp["account.balance"] == 100000
    assert resp["txn.hour"] == 22
    assert resp["txn.geo_is_home"] is True
    assert resp["txn.amount_pct_of_monthly_avg"] == (250 * 100) // 1
    assert resp["counterparty.is_new"] is False
    assert resp["counterparty.first_seen_days"] == 2
    assert resp["counterparty.confirmed_fraud"] is True
    assert resp["counterparty.mins_since_beneficiary_add"] == 15  # 15m45s rounded down

    # CARD_TXN has no geo and is not a TRANSFER
    card = _ev(
        4,
        "2026-12-10T23:00:00+06:00",
        "CARD_TXN",
        customer=_cust(),
        account_id="A-1",
        amount=500,
        card_id="CARD-1",
        merchant={"id": "M-1", "category": "GROCERY", "country": "BD"},
        entry_mode="POS",
    )
    _, resp_card = compute_facts_for_event(session, card, BUILTIN_FACT_NAMES)
    assert resp_card["txn.geo_is_home"] is None
    assert resp_card["counterparty.is_new"] is None
    assert resp_card["counterparty.first_seen_days"] is None
    assert resp_card["counterparty.confirmed_fraud"] is None
    assert resp_card["counterparty.mins_since_beneficiary_add"] is None


def test_every_feature_in_keyword_table() -> None:
    session = _make_session()
    base = parse_dhaka_timestamp("2026-12-10T22:00:00+06:00")

    def ts(offset_min: int, offset_sec: int = 0) -> str:
        return (base + timedelta(minutes=offset_min, seconds=offset_sec)).isoformat()

    history_events = [
        # T+0: LOGIN fail on C-1, D-1
        _ev(2, ts(0), "LOGIN", customer=_cust("C-1"), device_id="D-1", geo="Dhaka", success=False),
        # T+10: LOGIN success on C-1, D-2
        _ev(3, ts(10), "LOGIN", customer=_cust("C-1"), device_id="D-2", geo="Dhaka", success=True),
        # T+20: SIM_SWAP C-1
        _ev(4, ts(20), "SIM_SWAP", customer=_cust("C-1")),
        # T+30: DEVICE_CHANGE C-1 -> D-3
        _ev(5, ts(30), "DEVICE_CHANGE", customer=_cust("C-1"), old_device_id="D-1", new_device_id="D-3"),
        # T+40: PASSWORD_RESET C-1
        _ev(6, ts(40), "PASSWORD_RESET", customer=_cust("C-1"), device_id="D-3", method="CALL_CENTER"),
        # T+50: LOGIN fail C-2 on D-1 (same device D-1, different customer!)
        _ev(7, ts(50), "LOGIN", customer=_cust("C-2"), device_id="D-1", geo="Dhaka", success=False),
        # T+60: TRANSFER A-1 -> X-1 (15000, new payee, memo "hi") on D-1 (exactly 60m before T+120 -> inclusive!)
        _ev(
            8,
            ts(60),
            "TRANSFER",
            customer=_cust("C-1"),
            account_id="A-1",
            amount=15000,
            rail="NPSB",
            device_id="D-1",
            geo="Dhaka",
            counterparty={"account_id": "X-1", "bank": "EBL", "name": "Payee", "first_seen": None},
            memo="hi",
        ),
        # T+90: TRANSFER A-2 -> X-1 (5000, D-2) (different sender account to same payee X-1!)
        _ev(
            9,
            ts(90),
            "TRANSFER",
            customer=_cust("C-2"),
            account_id="A-2",
            amount=5000,
            rail="NPSB",
            device_id="D-2",
            geo="Dhaka",
            counterparty={"account_id": "X-1", "bank": "EBL", "name": "Payee", "first_seen": None},
            memo=None,
        ),
        # T+95: MFS_CASHOUT A-1 agent AG-1 (12000, D-1)
        _ev(10, ts(95), "MFS_CASHOUT", customer=_cust("C-1"), account_id="A-1", amount=12000, agent_id="AG-1", geo="Dhaka", memo="cash"),
        # T+105: BILL_PAY A-1 (500)
        _ev(11, ts(105), "BILL_PAY", customer=_cust("C-1"), account_id="A-1", amount=500, biller_category="GAS"),
        # T+115: CARD_TXN A-1 CARD-1 (80)
        _ev(
            12,
            ts(115),
            "CARD_TXN",
            customer=_cust("C-1"),
            account_id="A-1",
            amount=80,
            card_id="CARD-1",
            merchant={"id": "M-1", "category": "GROCERY", "country": "BD"},
            entry_mode="ONLINE",
        ),
        # T+118: LOGIN fail C-1 on D-1
        _ev(13, ts(118), "LOGIN", customer=_cust("C-1"), device_id="D-1", geo="Dhaka", success=False),
        # T+119: TRANSFER A-1 -> X-1 (2000, memo=None -> latest memo is None!)
        _ev(
            14,
            ts(119),
            "TRANSFER",
            customer=_cust("C-1"),
            account_id="A-1",
            amount=2000,
            rail="NPSB",
            device_id="D-1",
            geo="Dhaka",
            counterparty={"account_id": "X-1", "bank": "EBL", "name": "Payee", "first_seen": "2026-12-01"},
            memo=None,
        ),
    ]
    for h in history_events:
        record_event_in_history(session, h)

    # Current event at T+120: TRANSFER A-1 -> X-1, amount=3000, D-1
    cur_tr = _ev(
        15,
        ts(120),
        "TRANSFER",
        customer=_cust("C-1"),
        account_id="A-1",
        amount=3000,
        rail="NPSB",
        device_id="D-1",
        geo="Dhaka",
        counterparty={"account_id": "X-1", "bank": "EBL", "name": "Payee", "first_seen": None},
    )
    _, f_tr = compute_facts_for_event(session, cur_tr, FEATURE_REGISTRY.keys())

    # Inclusive boundary check: T+60 is exactly 60m before T+120 -> included!
    assert f_tr["f.cust_amt_60m"] == 15000 + 2000
    assert f_tr["f.dev_big_60m"] == 1  # T+60 (15000) on D-1; MFS_CASHOUT has no device_id
    assert f_tr["f.dev_fail_30m"] == 1  # T+118 on D-1
    assert f_tr["f.dev_people_60m"] == 1  # C-1 on D-1 in [60, 120] (C-2 failed login was at T+50)
    assert f_tr["f.devices_60m"] == 1  # D-1 login at T+118
    assert f_tr["f.failed_25m"] == 1
    assert f_tr["f.failed_logins_20m"] == 1
    assert f_tr["f.failed_logins_30m"] == 1
    assert f_tr["f.failed_logins_45m"] == 1
    assert f_tr["f.failed_logins_60m"] == 1
    assert f_tr["f.last_memo"] is None  # latest TRANSFER (seq 14) had memo=None!
    assert f_tr["f.last_out_memo"] is None  # latest TRANSFER/MFS (seq 14) had memo=None!
    assert f_tr["f.last_reset_method"] == "CALL_CENTER"
    assert f_tr["f.mins_since_device_change"] == 90
    assert f_tr["f.mins_since_fail"] == 2
    assert f_tr["f.mins_since_login"] == 110
    assert f_tr["f.mins_since_out"] == 1
    assert f_tr["f.mins_since_reset"] == 80
    assert f_tr["f.mins_since_sim_swap"] == 100
    assert f_tr["f.new_device"] == "D-3"
    assert f_tr["f.bills_20m"] == 1
    assert f_tr["f.cash_count_60m"] == 1
    assert f_tr["f.cash_max_45m"] == 12000
    assert f_tr["f.cashouts_10m"] == 0
    assert f_tr["f.out_cnt_60m"] == 5  # seq 8(T+60), 10(95), 11(105), 12(115), 14(119)
    assert f_tr["f.out_count_10m"] == 2  # seq 12(115), 14(119)
    assert f_tr["f.out_count_15m"] == 3  # seq 11, 12, 14
    assert f_tr["f.out_count_20m"] == 3
    assert f_tr["f.out_count_25m"] == 4  # seq 10, 11, 12, 14
    assert f_tr["f.out_count_30m"] == 4
    assert f_tr["f.out_new_sum_90m"] == 15000  # seq 8 had first_seen=None, seq 14 had date
    assert f_tr["f.out_sum_15m"] == 500 + 80 + 2000
    assert f_tr["f.out_sum_30m"] == 12000 + 500 + 80 + 2000
    assert f_tr["f.out_sum_30m_inc"] == 12000 + 500 + 80 + 2000 + 3000  # current included!
    assert f_tr["f.out_sum_60m"] == 15000 + 12000 + 500 + 80 + 2000
    assert f_tr["f.out_sum_90m"] == 15000 + 12000 + 500 + 80 + 2000
    assert f_tr["f.payers_60m"] == 2  # A-1 (T+60, T+119), A-2 (T+90)
    assert f_tr["f.cp_senders_30m"] == 2  # A-2 (T+90), A-1 (T+119, T+120)
    assert f_tr["f.senders_15m"] == 1  # A-1 (T+119, T+120)
    assert f_tr["f.senders_to_cp_60m"] == 2
    assert f_tr["f.tr_max_60m"] == 15000
    # Card features on TRANSFER have no card_id -> None (missing)
    assert f_tr["f.card_30m"] is None

    # Card features on CARD_TXN (at T+120, amount=200, CARD-1)
    cur_card = _ev(
        16,
        ts(120),
        "CARD_TXN",
        customer=_cust("C-1"),
        account_id="A-1",
        amount=200,
        card_id="CARD-1",
        merchant={"id": "M-1", "category": "GROCERY", "country": "BD"},
        entry_mode="ONLINE",
    )
    _, f_card = compute_facts_for_event(session, cur_card, FEATURE_REGISTRY.keys())
    assert f_card["f.card_cnt_5m"] == 1
    assert f_card["f.card_count_10m"] == 1
    assert f_card["f.card_txn_15m"] == 1
    assert f_card["f.card_30m"] == 1
    assert f_card["f.small_card_10m"] == 1
    assert f_card["f.card_max_30m"] == 80
    assert f_card["f.card_max_120m"] == 200  # current event included!

    # MFS agent feature on MFS_CASHOUT (at T+120, AG-2)
    cur_mfs = _ev(
        17,
        ts(120),
        "MFS_CASHOUT",
        customer=_cust("C-1"),
        account_id="A-1",
        amount=1000,
        agent_id="AG-2",
        geo="Dhaka",
    )
    _, f_mfs = compute_facts_for_event(session, cur_mfs, ["f.agents_90m"])
    assert f_mfs["f.agents_90m"] == 2  # AG-1 (T+95) + AG-2 (current)
