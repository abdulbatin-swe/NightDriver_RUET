"""Analyst verdict handling for holds and confirmed fraudulent payees."""

from app.banking.balance_manager import credit_account
from app.models.events import EventType
from app.models.session import SessionState


def apply_analyst_verdict(session: SessionState, ref_seq: int, verdict: str) -> None:
    """Apply an ANALYST_VERDICT for ref_seq according to Problem Statement Section 10.4."""
    ref_entry = session.events_by_seq.get(ref_seq)
    if (
        verdict == "FRAUD"
        and ref_entry is not None
        and ref_entry.type == EventType.TRANSFER.value
    ):
        cp = ref_entry.raw.get("counterparty")
        if isinstance(cp, dict) and isinstance(cp.get("account_id"), str):
            session.confirmed_fraud_payees.add(cp["account_id"])

    hold = session.holds.get(ref_seq)
    if hold is None or hold.status != "OPEN":
        return

    if verdict == "FRAUD":
        credit_account(session, hold.account_id, hold.amount)
        hold.status = "RELEASED"
    elif verdict == "LEGIT":
        hold.status = "CAPTURED"
        if (
            hold.event_type == EventType.TRANSFER.value
            and hold.rail == "INTERNAL"
            and hold.receiving_account_id is not None
        ):
            credit_account(session, hold.receiving_account_id, hold.amount)
