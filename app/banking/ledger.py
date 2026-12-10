"""Decision pipeline and ledger application per Problem Statement Section 10.2."""

from typing import Any

from app.banking.balance_manager import (
    credit_account,
    debit_account,
    get_available_balance,
)
from app.banking.freeze_manager import freeze_account, is_frozen
from app.banking.hold_manager import (
    consume_hold_capacity,
    has_hold_capacity,
    reserve_hold,
)
from app.features.feature_engine import compute_facts_for_event
from app.models.events import MONEY_IN_TYPES, EventType, ValidatedEvent
from app.models.responses import build_money_response
from app.models.rules import Decision, ReasonCode
from app.models.session import SessionState
from app.rules.evaluator import evaluate_ruleset
from app.rules.rule_manager import get_all_referenced_facts


def _format_facts_summary(response_facts: dict[str, Any]) -> str:
    parts: list[str] = []
    for k, v in response_facts.items():
        if isinstance(v, bool):
            parts.append(f"{k}={'true' if v else 'false'}")
        elif v is None:
            parts.append(f"{k}=null")
        else:
            parts.append(f"{k}={v}")
    return ", ".join(parts)


def process_money_event(session: SessionState, event: ValidatedEvent) -> dict[str, Any]:
    """Execute the exact 7-step money-event decision pipeline (PS Section 10.2)."""
    account_id: str = event.raw["account_id"]
    amount: int = event.raw["amount"]

    # Step 1: Money coming in (SALARY_CREDIT, REMITTANCE_IN)
    if event.type.value in MONEY_IN_TYPES:
        new_bal = credit_account(session, account_id, amount)
        return build_money_response(
            decision=Decision.APPROVE.value,
            reason_codes=[ReasonCode.NONE.value],
            matched_rules=[],
            actions=[],
            balance_after=new_bal,
            explanation=(
                f"APPROVE incoming {event.type.value} of {amount} Taka "
                f"credited to {account_id}."
            ),
        )

    # Step 2: Frozen account check
    if is_frozen(session, account_id):
        bal = get_available_balance(session, account_id)
        return build_money_response(
            decision=Decision.DECLINE.value,
            reason_codes=[ReasonCode.ACCOUNT_FROZEN.value],
            matched_rules=[],
            actions=[],
            balance_after=bal,
            explanation=(
                f"DECLINE {event.type.value} of {amount} Taka from {account_id}: "
                "account is frozen (ACCOUNT_FROZEN)."
            ),
        )

    # Step 3: Funds check
    available = get_available_balance(session, account_id)
    if available < amount:
        return build_money_response(
            decision=Decision.DECLINE.value,
            reason_codes=[ReasonCode.INSUFFICIENT_FUNDS.value],
            matched_rules=[],
            actions=[],
            balance_after=available,
            explanation=(
                f"DECLINE {event.type.value} of {amount} Taka from {account_id}: "
                f"available balance {available} is lower than {amount} (INSUFFICIENT_FUNDS)."
            ),
        )

    # Step 4: Rule engine
    referenced_facts = get_all_referenced_facts(session.ruleset)
    eval_facts, response_facts = compute_facts_for_event(session, event, referenced_facts)
    decision, reason_codes, matched_rules, should_freeze = evaluate_ruleset(
        session.ruleset, eval_facts
    )

    # Step 5: Hold capacity
    if decision == Decision.HOLD:
        if not has_hold_capacity(session, event.ts):
            decision = Decision.APPROVE
            reason_codes = [ReasonCode.HOLD_CAPACITY_EXCEEDED.value]
        else:
            consume_hold_capacity(session, event.ts)

    # Step 6: Freeze
    if decision == Decision.DECLINE and should_freeze:
        actions = [{"type": "FREEZE", "account_id": account_id}]
        freeze_account(session, account_id)
    else:
        actions = []

    # Step 7: Apply money effect
    if decision == Decision.APPROVE:
        debit_account(session, account_id, amount)
        if event.type == EventType.TRANSFER and event.raw["rail"] == "INTERNAL":
            credit_account(session, event.raw["counterparty"]["account_id"], amount)
    elif decision == Decision.HOLD:
        is_internal = event.type == EventType.TRANSFER and event.raw["rail"] == "INTERNAL"
        recv_acc = event.raw["counterparty"]["account_id"] if is_internal else None
        rail = event.raw.get("rail") if event.type == EventType.TRANSFER else None
        reserve_hold(
            session,
            seq=event.seq,
            account_id=account_id,
            amount=amount,
            event_type=event.type.value,
            rail=rail,
            receiving_account_id=recv_acc,
        )

    balance_after = get_available_balance(session, account_id)

    rule_desc = ", ".join(matched_rules) if matched_rules else "default"
    reason_desc = ", ".join(reason_codes)
    facts_desc = _format_facts_summary(response_facts)
    explanation = f"{decision.value} by {rule_desc} ({reason_desc})"
    if actions:
        explanation += f" with FREEZE on {account_id}"
    if facts_desc:
        explanation += f"; facts: {facts_desc}."
    else:
        explanation += "."

    return build_money_response(
        decision=decision.value,
        reason_codes=reason_codes,
        matched_rules=matched_rules,
        actions=actions,
        balance_after=balance_after,
        facts=response_facts,
        explanation=explanation,
    )
