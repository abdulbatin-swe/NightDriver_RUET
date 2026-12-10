"""Hold reservation and hourly analyst capacity tracking."""

from datetime import datetime

from app.banking.balance_manager import debit_account
from app.models.session import HoldRecord, SessionState
from app.utils.timestamps import dhaka_hour_bucket


def has_hold_capacity(session: SessionState, event_ts: datetime) -> bool:
    """Return True if analysts still have capacity in the Dhaka hour of event_ts."""
    bucket = dhaka_hour_bucket(event_ts)
    used = session.holds_per_hour.get(bucket, 0)
    return used < session.hold_capacity_per_hour


def consume_hold_capacity(session: SessionState, event_ts: datetime) -> None:
    """Record one final HOLD in the Dhaka hour of event_ts."""
    bucket = dhaka_hour_bucket(event_ts)
    session.holds_per_hour[bucket] = session.holds_per_hour.get(bucket, 0) + 1


def reserve_hold(
    session: SessionState,
    *,
    seq: int,
    account_id: str,
    amount: int,
    event_type: str,
    rail: str | None = None,
    receiving_account_id: str | None = None,
) -> HoldRecord:
    """Reserve funds for a HOLD decision and register an open HoldRecord."""
    debit_account(session, account_id, amount)
    record = HoldRecord(
        seq=seq,
        account_id=account_id,
        amount=amount,
        event_type=event_type,
        rail=rail,
        receiving_account_id=receiving_account_id,
        status="OPEN",
    )
    session.holds[seq] = record
    return record
