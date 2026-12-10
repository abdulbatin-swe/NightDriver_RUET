"""Event constants and typed event structures for all 15 event types."""

from datetime import date, datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict


class EventType(str, Enum):
    ANALYST_VERDICT = "ANALYST_VERDICT"
    BENEFICIARY_ADD = "BENEFICIARY_ADD"
    BILL_PAY = "BILL_PAY"
    CARD_TXN = "CARD_TXN"
    DEVICE_CHANGE = "DEVICE_CHANGE"
    LOGIN = "LOGIN"
    MFS_CASHOUT = "MFS_CASHOUT"
    PASSWORD_RESET = "PASSWORD_RESET"
    REMITTANCE_IN = "REMITTANCE_IN"
    RULES_UPDATE = "RULES_UPDATE"
    SALARY_CREDIT = "SALARY_CREDIT"
    SESSION_END = "SESSION_END"
    SESSION_START = "SESSION_START"
    SIM_SWAP = "SIM_SWAP"
    TRANSFER = "TRANSFER"


MONEY_IN_TYPES = frozenset({
    EventType.SALARY_CREDIT.value,
    EventType.REMITTANCE_IN.value,
})

MONEY_OUT_TYPES = frozenset({
    EventType.TRANSFER.value,
    EventType.MFS_CASHOUT.value,
    EventType.CARD_TXN.value,
    EventType.BILL_PAY.value,
})

MONEY_EVENT_TYPES = MONEY_IN_TYPES | MONEY_OUT_TYPES

CUSTOMER_SEGMENTS = frozenset({
    "STUDENT",
    "SALARIED",
    "BUSINESS",
    "ELDERLY",
    "EXPAT_FAMILY",
    "GENERAL",
})

AGE_BANDS = frozenset({"18-25", "26-35", "36-45", "46-59", "60+"})
TRANSFER_RAILS = frozenset({"NPSB", "BEFTN", "RTGS", "INTERNAL"})
CARD_ENTRY_MODES = frozenset({"ONLINE", "POS"})
VERDICT_VALUES = frozenset({"FRAUD", "LEGIT"})


class CustomerInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    segment: str
    age_band: str
    account_age_days: int
    last_active_days: int
    avg_monthly_out: int
    home_geo: str


class ValidatedEvent(BaseModel):
    """Normalized internal representation of a validated event."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    session_id: str
    seq: int
    type: EventType
    ts: datetime
    received_at: datetime
    raw: dict[str, Any]
    canonical_payload: str
    parsed_first_seen: date | None = None
