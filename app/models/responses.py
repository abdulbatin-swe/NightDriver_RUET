"""Response and error models matching Problem Statement Section 8."""

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class ErrorResponse(BaseModel):
    """Error response body: {"error": "<CODE>"}."""

    model_config = ConfigDict(extra="ignore")
    error: str = Field(..., examples=["MISSING_FIELD"])


class ActionModel(BaseModel):
    """Action entry in a decision response."""

    type: Literal["FREEZE"] = "FREEZE"
    account_id: str = Field(..., examples=["A-113"])


class DecideResponse(BaseModel):
    """OpenAPI schema for HTTP 200 responses from POST /decide."""

    decision: Literal["APPROVE", "HOLD", "DECLINE", "ACK"]
    reason_codes: list[str]
    matched_rules: list[str]
    actions: list[ActionModel]
    balance_after: int | None = None
    facts: dict[str, Any] | None = None
    explanation: str | None = None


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
