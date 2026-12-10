"""Idempotency and payload-mismatch checks for sequence deliveries."""

from typing import Any

from app.models.events import ValidatedEvent
from app.models.session import SessionState, StoredResponse


def check_processed_idempotency(
    session: SessionState, event: ValidatedEvent
) -> tuple[int, dict[str, Any]] | None:
    """Return stored (status, body) or 409 PAYLOAD_MISMATCH if seq was already processed."""
    stored = session.processed.get(event.seq)
    if stored is None:
        return None
    if stored.canonical_payload == event.canonical_payload:
        return stored.status_code, stored.body
    return 409, {"error": "PAYLOAD_MISMATCH"}


def store_processed_response(
    session: SessionState,
    event: ValidatedEvent,
    status_code: int,
    body: dict[str, Any],
) -> None:
    """Persist the first-time response for seq so duplicates always replay it."""
    session.processed[event.seq] = StoredResponse(
        canonical_payload=event.canonical_payload,
        status_code=status_code,
        body=body,
    )
