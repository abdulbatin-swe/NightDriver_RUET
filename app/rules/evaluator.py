"""Compiled rule and condition evaluator."""

from typing import Any

from app.models.rules import (
    AllCondition,
    AnyCondition,
    CompiledRuleset,
    Condition,
    Decision,
    LeafCondition,
    NotCondition,
    ReasonCode,
    RuleOutcome,
)
from app.rules.operators import evaluate_operator


def evaluate_condition(cond: Condition, facts: dict[str, Any]) -> bool:
    """Evaluate a Condition tree against resolved facts. Always returns bool."""
    if isinstance(cond, LeafCondition):
        return evaluate_operator(cond.op, facts.get(cond.fact), cond.value)
    if isinstance(cond, AllCondition):
        return all(evaluate_condition(c, facts) for c in cond.children)
    if isinstance(cond, AnyCondition):
        return any(evaluate_condition(c, facts) for c in cond.children)
    if isinstance(cond, NotCondition):
        return not evaluate_condition(cond.child, facts)
    return False


def evaluate_ruleset(
    ruleset: CompiledRuleset,
    eval_facts: dict[str, Any],
) -> tuple[Decision, list[str], list[str], bool]:
    """Evaluate enabled rules in priority/id order.

    Returns (decision, reason_codes, matched_rule_ids, freeze_flag).
    """
    matched_ids: list[str] = []
    matched_outcomes: list[RuleOutcome] = []

    for rule in ruleset.rules:
        if not rule.enabled:
            continue
        if evaluate_condition(rule.when, eval_facts):
            matched_ids.append(rule.id)
            matched_outcomes.append(rule.then)
            if rule.stop:
                break

    if not matched_outcomes:
        return (
            ruleset.default_decision,
            [ruleset.default_reason.value],
            [],
            False,
        )

    if any(o.decision == Decision.DECLINE for o in matched_outcomes):
        final_decision = Decision.DECLINE
    elif any(o.decision == Decision.HOLD for o in matched_outcomes):
        final_decision = Decision.HOLD
    else:
        final_decision = Decision.APPROVE

    should_freeze = final_decision == Decision.DECLINE and any(
        o.decision == Decision.DECLINE and o.freeze for o in matched_outcomes
    )

    reason_codes: list[str] = []
    seen_reasons: set[str] = set()
    for outcome in matched_outcomes:
        code = outcome.reason.value
        if code != ReasonCode.NONE.value and code not in seen_reasons:
            seen_reasons.add(code)
            reason_codes.append(code)

    if not reason_codes:
        reason_codes = [ReasonCode.NONE.value]

    return final_decision, reason_codes, matched_ids, should_freeze
