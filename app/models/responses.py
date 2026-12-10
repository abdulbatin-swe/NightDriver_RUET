"""Response and error models matching Problem Statement Section 8."""

from typing import Any
from pydantic import BaseModel, ConfigDict


class ErrorResponse(BaseModel):
    """Error response body: {"error": "<CODE>"}."""

    model_config = ConfigDict(extra="ignore")
    error: str


class ActionModel(BaseModel):
    """Action entry in a decision response."""

    type: str
    account_id: str


def build_ack_response() -> dict[str, Any]:
    """Return the exact canonical ACK response for non-money events."""
    return {
        "decision": "ACK",
        "reason_codes": ["NONE"],
        "matched_rules": [],
        "actions": [],
    }


def build_money_response(
    *,
    decision: str,
    reason_codes: list[str],
    matched_rules: list[str],
    actions: list[dict[str, str]],
    balance_after: int,
    explanation: str,
    facts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct a decision response for a money event."""
    body: dict[str, Any] = {
        "decision": decision,
        "reason_codes": reason_codes,
        "matched_rules": matched_rules,
        "actions": actions,
        "balance_after": balance_after,
    }
    if facts is not None:
        body["facts"] = facts
    body["explanation"] = explanation
    return body
