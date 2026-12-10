"""Resolution of event.* fields and built-in facts."""

from typing import Any

from app.models.events import MONEY_OUT_TYPES, EventType, ValidatedEvent
from app.models.session import SessionState
from app.utils.json_utils import get_dotted_path
from app.utils.timestamps import DHAKA_TZ, whole_minutes_between


def resolve_event_field(event: ValidatedEvent, fact_name: str) -> Any:
    """Resolve an event.<path> fact on the current event, or None if missing."""
    path = fact_name[len("event.") :]
    if not path:
        return None
    return get_dotted_path(event.raw, path)


def resolve_builtin_fact(session: SessionState, event: ValidatedEvent, fact_name: str) -> Any:
    """Compute a built-in fact from Rule Language Section 2."""
    is_money_out = event.type.value in MONEY_OUT_TYPES
    raw = event.raw

    if fact_name == "account.balance":
        if not is_money_out:
            return None
        return session.accounts[raw["account_id"]].available_balance

    if fact_name == "txn.hour":
        if not is_money_out:
            return None
        return event.ts.astimezone(DHAKA_TZ).hour

    if fact_name == "txn.geo_is_home":
        if not is_money_out or "geo" not in raw or raw["geo"] is None:
            return None
        home_geo = get_dotted_path(raw, "customer.home_geo")
        if home_geo is None:
            return None
        return raw["geo"] == home_geo

    if fact_name == "txn.amount_pct_of_monthly_avg":
        if not is_money_out:
            return None
        amount = raw["amount"]
        avg_monthly = raw["customer"]["avg_monthly_out"]
        return (amount * 100) // max(1, avg_monthly)

    if event.type != EventType.TRANSFER:
        return None

    cp = raw["counterparty"]

    if fact_name == "counterparty.is_new":
        return cp["first_seen"] is None

    if fact_name == "counterparty.first_seen_days":
        if event.parsed_first_seen is None:
            return None
        event_date = event.ts.astimezone(DHAKA_TZ).date()
        return (event_date - event.parsed_first_seen).days

    if fact_name == "counterparty.confirmed_fraud":
        return cp["account_id"] in session.confirmed_fraud_payees

    if fact_name == "counterparty.mins_since_beneficiary_add":
        customer_id = raw["customer"]["id"]
        payee_id = cp["account_id"]
        add_ts = session.beneficiary_adds.get((customer_id, payee_id))
        if add_ts is None:
            return None
        return whole_minutes_between(add_ts, event.ts)

    return None
