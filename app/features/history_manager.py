"""Session history storage and indexed lookup helpers."""

from app.models.events import EventType, ValidatedEvent
from app.models.session import HistoryEntry, SessionState
from app.utils.json_utils import get_dotted_path


def record_event_in_history(session: SessionState, event: ValidatedEvent) -> HistoryEntry:
    """Append a valid, non-duplicate processed event to session history in seq order."""
    raw = event.raw
    customer_id = get_dotted_path(raw, "customer.id")
    account_id = raw.get("account_id")
    device_id = raw.get("device_id")
    card_id = raw.get("card_id")
    cp_account_id = get_dotted_path(raw, "counterparty.account_id")

    entry = HistoryEntry(
        seq=event.seq,
        type=event.type.value,
        ts=event.ts,
        raw=raw,
        customer_id=customer_id if isinstance(customer_id, str) else None,
        account_id=account_id if isinstance(account_id, str) else None,
        device_id=device_id if isinstance(device_id, str) else None,
        card_id=card_id if isinstance(card_id, str) else None,
        counterparty_account_id=cp_account_id if isinstance(cp_account_id, str) else None,
    )
    session.history.append(entry)
    session.events_by_seq[event.seq] = entry

    if event.type == EventType.BENEFICIARY_ADD:
        ben_acc = get_dotted_path(raw, "beneficiary.account_id")
        if isinstance(customer_id, str) and isinstance(ben_acc, str):
            session.beneficiary_adds[(customer_id, ben_acc)] = event.ts

    return entry
