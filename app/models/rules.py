"""Data models for rulesets, compiled rules, and rule evaluation."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Decision(str, Enum):
    APPROVE = "APPROVE"
    HOLD = "HOLD"
    DECLINE = "DECLINE"
    ACK = "ACK"


class ReasonCode(str, Enum):
    ACCOUNT_TAKEOVER = "ACCOUNT_TAKEOVER"
    MULE_ACTIVITY = "MULE_ACTIVITY"
    SOCIAL_ENGINEERING_SCAM = "SOCIAL_ENGINEERING_SCAM"
    CARD_TESTING = "CARD_TESTING"
    DORMANT_REACTIVATION = "DORMANT_REACTIVATION"
    NONE = "NONE"
    # System codes (never used by rules, only pipeline)
    ACCOUNT_FROZEN = "ACCOUNT_FROZEN"
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
    HOLD_CAPACITY_EXCEEDED = "HOLD_CAPACITY_EXCEEDED"


RULE_REASON_CODES = {
    ReasonCode.ACCOUNT_TAKEOVER.value,
    ReasonCode.MULE_ACTIVITY.value,
    ReasonCode.SOCIAL_ENGINEERING_SCAM.value,
    ReasonCode.CARD_TESTING.value,
    ReasonCode.DORMANT_REACTIVATION.value,
    ReasonCode.NONE.value,
}

RULE_DECISIONS = {
    Decision.APPROVE.value,
    Decision.HOLD.value,
    Decision.DECLINE.value,
}


class Operator(str, Enum):
    EQ = "eq"
    NEQ = "neq"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IN = "in"
    NOT_IN = "not_in"
    CONTAINS_ANY = "contains_any"
    IS_MISSING = "is_missing"


@dataclass(frozen=True)
class LeafCondition:
    fact: str
    op: Operator
    value: Any = None


@dataclass(frozen=True)
class AllCondition:
    children: tuple["Condition", ...]


@dataclass(frozen=True)
class AnyCondition:
    children: tuple["Condition", ...]


@dataclass(frozen=True)
class NotCondition:
    child: "Condition"


Condition = LeafCondition | AllCondition | AnyCondition | NotCondition


@dataclass(frozen=True)
class RuleOutcome:
    decision: Decision
    reason: ReasonCode
    freeze: bool = False


@dataclass(frozen=True)
class CompiledRule:
    id: str
    priority: int
    enabled: bool
    when: Condition
    then: RuleOutcome
    stop: bool
    referenced_facts: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class CompiledRuleset:
    version: str
    default_decision: Decision
    default_reason: ReasonCode
    rules: tuple[CompiledRule, ...]  # already sorted by (priority, id)
    enabled_facts: frozenset[str] = field(default_factory=frozenset)
