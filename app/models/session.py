"""Session state models for isolated per-night execution."""

import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from app.models.rules import CompiledRuleset


@dataclass
class AccountState:
    account_id: str
    customer_id: str
    available_balance: int
    frozen: bool = False


@dataclass
class HoldRecord:
    seq: int
    account_id: str
    amount: int
    event_type: str
    rail: str | None = None
    receiving_account_id: str | None = None
    status: str = "OPEN"  # OPEN | RELEASED | CAPTURED


@dataclass(frozen=True)
class StoredResponse:
    canonical_payload: str
    status_code: int
    body: dict[str, Any]


@dataclass
class PendingEvent:
    seq: int
    event: Any  # ValidatedEvent
    arrived_at: float  # time.monotonic()
    future: asyncio.Future[tuple[int, dict[str, Any]]]


@dataclass
class HistoryEntry:
    seq: int
    type: str
    ts: datetime
    raw: dict[str, Any]
    customer_id: str | None
    account_id: str | None
    device_id: str | None
    card_id: str | None
    counterparty_account_id: str | None


@dataclass
class SessionState:
    session_id: str
    night_start: datetime
    night_end: datetime
    hold_capacity_per_hour: int
    gap_timeout_ms: int
    ruleset: CompiledRuleset
    accounts: dict[str, AccountState] = field(default_factory=dict)
    holds: dict[int, HoldRecord] = field(default_factory=dict)
    holds_per_hour: dict[tuple[date, int], int] = field(default_factory=dict)
    confirmed_fraud_payees: set[str] = field(default_factory=set)
    beneficiary_adds: dict[tuple[str, str], datetime] = field(default_factory=dict)
    processed: dict[int, StoredResponse] = field(default_factory=dict)
    given_up_seqs: set[int] = field(default_factory=set)
    pending: dict[int, PendingEvent] = field(default_factory=dict)
    next_seq: int = 1
    history: list[HistoryEntry] = field(default_factory=list)
    events_by_seq: dict[int, HistoryEntry] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    gap_timer_task: asyncio.Task[None] | None = None
    gap_deadline: float | None = None
