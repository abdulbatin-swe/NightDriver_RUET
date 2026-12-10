"""Event constants, OpenAPI request schemas, and typed event structures for all 15 event types."""

from datetime import date, datetime
from enum import Enum
from typing import Annotated, Any, Literal, Union
from pydantic import BaseModel, ConfigDict, Field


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
    model_config = ConfigDict(extra="allow")

    id: str = Field(..., min_length=1, examples=["C-113"])
    segment: Literal["STUDENT", "SALARIED", "BUSINESS", "ELDERLY", "EXPAT_FAMILY", "GENERAL"]
    age_band: Literal["18-25", "26-35", "36-45", "46-59", "60+"]
    account_age_days: int = Field(..., ge=0)
    last_active_days: int = Field(..., ge=0)
    avg_monthly_out: int = Field(..., ge=0)
    home_geo: str = Field(..., examples=["Rajshahi"])


class CounterpartyInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    account_id: str = Field(..., examples=["X-771"])
    bank: str = Field(..., examples=["Eastern Bank"])
    name: str = Field(..., examples=["Rakib Traders"])
    first_seen: date | None = Field(..., description="YYYY-MM-DD date or null if never paid before")


class BeneficiaryInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    account_id: str = Field(..., examples=["X-771"])
    bank: str = Field(..., examples=["Eastern Bank"])
    name: str = Field(..., examples=["Rakib Traders"])


class MerchantInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(..., examples=["M-101"])
    category: str = Field(..., examples=["GROCERY"])
    country: str = Field(..., examples=["BD"])


class AccountConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    account_id: str = Field(..., min_length=1, examples=["A-113"])
    customer_id: str = Field(..., min_length=1, examples=["C-113"])
    balance: int = Field(..., ge=0, examples=[80000])


class RuleDefaultConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    decision: Literal["APPROVE", "HOLD", "DECLINE"]
    reason: Literal[
        "ACCOUNT_TAKEOVER",
        "MULE_ACTIVITY",
        "SOCIAL_ENGINEERING_SCAM",
        "CARD_TESTING",
        "DORMANT_REACTIVATION",
        "NONE",
    ]


class RuleDefinition(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(..., min_length=1, examples=["R-ATO-02"])
    priority: int = Field(..., examples=[10])
    enabled: bool = Field(..., examples=[True])
    text: str = Field(
        ...,
        examples=[
            "If the customer's SIM was swapped 60 minutes ago or less, then hold it for the analysts as an account takeover, and keep checking the rest."
        ],
    )


class RulesetConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    version: str = Field(..., examples=["R-1"])
    default: RuleDefaultConfig
    rules: list[RuleDefinition]


class SessionConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    night_start: str = Field(..., examples=["2026-12-10T22:30:00+06:00"])
    night_end: str = Field(..., examples=["2026-12-11T04:00:00+06:00"])
    hold_capacity_per_hour: int = Field(..., ge=0, examples=[5])
    gap_timeout_ms: int = Field(..., ge=0, examples=[1500])
    accounts: list[AccountConfig]
    rules: RulesetConfig


class EventEnvelope(BaseModel):
    """Common envelope shared by all 15 event types."""

    model_config = ConfigDict(extra="allow")

    session_id: str = Field(..., min_length=1, examples=["S-014"])
    seq: int = Field(..., ge=1, examples=[1])
    ts: str = Field(
        ...,
        description="Bangladesh time timestamp YYYY-MM-DDTHH:MM:SS+06:00",
        examples=["2026-12-10T22:30:00+06:00"],
    )
    received_at: str = Field(
        ...,
        description="Bangladesh time timestamp YYYY-MM-DDTHH:MM:SS+06:00",
        examples=["2026-12-10T22:30:00+06:00"],
    )


class SessionStartEvent(EventEnvelope):
    type: Literal["SESSION_START"] = "SESSION_START"
    config: SessionConfig


class SessionEndEvent(EventEnvelope):
    type: Literal["SESSION_END"] = "SESSION_END"


class LoginEvent(EventEnvelope):
    type: Literal["LOGIN"] = "LOGIN"
    customer: CustomerInfo
    device_id: str = Field(..., examples=["D-ff02"])
    geo: str = Field(..., examples=["Dhaka"])
    success: bool


class SimSwapEvent(EventEnvelope):
    type: Literal["SIM_SWAP"] = "SIM_SWAP"
    customer: CustomerInfo


class DeviceChangeEvent(EventEnvelope):
    type: Literal["DEVICE_CHANGE"] = "DEVICE_CHANGE"
    customer: CustomerInfo
    old_device_id: str = Field(..., examples=["D-01"])
    new_device_id: str = Field(..., examples=["D-02"])


class PasswordResetEvent(EventEnvelope):
    type: Literal["PASSWORD_RESET"] = "PASSWORD_RESET"
    customer: CustomerInfo
    device_id: str = Field(..., examples=["D-02"])
    method: str = Field(..., examples=["SMS_OTP"])


class BeneficiaryAddEvent(EventEnvelope):
    type: Literal["BENEFICIARY_ADD"] = "BENEFICIARY_ADD"
    customer: CustomerInfo
    beneficiary: BeneficiaryInfo


class TransferEvent(EventEnvelope):
    type: Literal["TRANSFER"] = "TRANSFER"
    customer: CustomerInfo
    account_id: str = Field(..., min_length=1, examples=["A-113"])
    amount: int = Field(..., gt=0, examples=[15000])
    rail: Literal["NPSB", "BEFTN", "RTGS", "INTERNAL"]
    device_id: str = Field(..., examples=["D-ff02"])
    geo: str = Field(..., examples=["Dhaka"])
    counterparty: CounterpartyInfo
    memo: str | None = Field(default=None, examples=["invest bonus"])


class MfsCashoutEvent(EventEnvelope):
    type: Literal["MFS_CASHOUT"] = "MFS_CASHOUT"
    customer: CustomerInfo
    account_id: str = Field(..., min_length=1, examples=["A-113"])
    amount: int = Field(..., gt=0, examples=[5000])
    agent_id: str = Field(..., examples=["AG-12"])
    geo: str = Field(..., examples=["Dhaka"])
    memo: str | None = Field(default=None)


class CardTxnEvent(EventEnvelope):
    type: Literal["CARD_TXN"] = "CARD_TXN"
    customer: CustomerInfo
    account_id: str = Field(..., min_length=1, examples=["A-113"])
    amount: int = Field(..., gt=0, examples=[2500])
    card_id: str = Field(..., examples=["CARD-01"])
    merchant: MerchantInfo
    entry_mode: Literal["ONLINE", "POS"]


class BillPayEvent(EventEnvelope):
    type: Literal["BILL_PAY"] = "BILL_PAY"
    customer: CustomerInfo
    account_id: str = Field(..., min_length=1, examples=["A-113"])
    amount: int = Field(..., gt=0, examples=[1200])
    biller_category: str = Field(..., examples=["ELECTRICITY"])


class SalaryCreditEvent(EventEnvelope):
    type: Literal["SALARY_CREDIT"] = "SALARY_CREDIT"
    customer: CustomerInfo
    account_id: str = Field(..., min_length=1, examples=["A-113"])
    amount: int = Field(..., gt=0, examples=[45000])
    source: str = Field(..., examples=["ACME Ltd"])


class RemittanceInEvent(EventEnvelope):
    type: Literal["REMITTANCE_IN"] = "REMITTANCE_IN"
    customer: CustomerInfo
    account_id: str = Field(..., min_length=1, examples=["A-113"])
    amount: int = Field(..., gt=0, examples=[30000])
    source_country: str = Field(..., examples=["AE"])


class RulesUpdateEvent(EventEnvelope):
    type: Literal["RULES_UPDATE"] = "RULES_UPDATE"
    rules: RulesetConfig


class AnalystVerdictEvent(EventEnvelope):
    type: Literal["ANALYST_VERDICT"] = "ANALYST_VERDICT"
    ref_seq: int = Field(..., ge=1, examples=[6])
    verdict: Literal["FRAUD", "LEGIT"]


DecideEventRequest = Annotated[
    Union[
        SessionStartEvent,
        SessionEndEvent,
        LoginEvent,
        SimSwapEvent,
        DeviceChangeEvent,
        PasswordResetEvent,
        BeneficiaryAddEvent,
        TransferEvent,
        MfsCashoutEvent,
        CardTxnEvent,
        BillPayEvent,
        SalaryCreditEvent,
        RemittanceInEvent,
        RulesUpdateEvent,
        AnalystVerdictEvent,
    ],
    Field(discriminator="type"),
]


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
