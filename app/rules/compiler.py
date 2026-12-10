"""Deterministic natural-language ruleset compiler."""

from app.features.feature_registry import KNOWN_RESPONSE_FACT_NAMES
from app.models.rules import (
    AllCondition,
    AnyCondition,
    CompiledRule,
    CompiledRuleset,
    Condition,
    Decision,
    LeafCondition,
    NotCondition,
    ReasonCode,
)
from app.rules.condition_builder import parse_condition
from app.rules.parser import RuleCompileError, mask_quotes, parse_outcome_and_stop


def _collect_facts(cond: Condition, out: set[str]) -> None:
    if isinstance(cond, LeafCondition):
        out.add(cond.fact)
    elif isinstance(cond, (AllCondition, AnyCondition)):
        for child in cond.children:
            _collect_facts(child, out)
    elif isinstance(cond, NotCondition):
        _collect_facts(cond.child, out)


def compile_rule(rule_dict: dict) -> CompiledRule:
    """Compile one JSON rule object with English 'text' into a CompiledRule."""
    rule_id: str = rule_dict["id"]
    priority: int = rule_dict["priority"]
    enabled: bool = rule_dict["enabled"]
    text: str = rule_dict["text"]

    if not enabled:
        # Disabled rules are skipped completely; keep dummy condition if desired or compile safely
        try:
            mask = mask_quotes(text)
            cond_text, outcome, stop = parse_outcome_and_stop(mask.masked_text)
            when = parse_condition(cond_text, mask)
        except RuleCompileError:
            # Disabled rules are never evaluated and their facts are never emitted;
            # still compile when valid, or fail if malformed text? RL §1.8: "If you cannot compile a ruleset..."
            raise
    else:
        mask = mask_quotes(text)
        cond_text, outcome, stop = parse_outcome_and_stop(mask.masked_text)
        when = parse_condition(cond_text, mask)

    facts: set[str] = set()
    _collect_facts(when, facts)

    return CompiledRule(
        id=rule_id,
        priority=priority,
        enabled=enabled,
        when=when,
        then=outcome,
        stop=stop,
        referenced_facts=frozenset(facts),
    )


def compile_ruleset(ruleset_dict: dict) -> CompiledRuleset:
    """Compile a full ruleset dictionary into a sorted CompiledRuleset.

    Raises RuleCompileError if any rule fails to compile.
    """
    version: str = ruleset_dict["version"]
    default_obj = ruleset_dict["default"]
    default_decision = Decision(default_obj["decision"])
    default_reason = ReasonCode(default_obj["reason"])

    compiled_rules = [compile_rule(r) for r in ruleset_dict["rules"]]
    # Lower priority first; ties broken by id in ascending code-point order
    compiled_rules.sort(key=lambda r: (r.priority, r.id))

    enabled_facts: set[str] = set()
    for r in compiled_rules:
        if r.enabled:
            for f in r.referenced_facts:
                if f in KNOWN_RESPONSE_FACT_NAMES:
                    enabled_facts.add(f)

    return CompiledRuleset(
        version=version,
        default_decision=default_decision,
        default_reason=default_reason,
        rules=tuple(compiled_rules),
        enabled_facts=frozenset(enabled_facts),
    )


def build_empty_fallback_ruleset(ruleset_dict: dict) -> CompiledRuleset:
    """Build an empty-rules fallback ruleset keeping default decision/reason after failed SESSION_START."""
    default_obj = ruleset_dict["default"]
    return CompiledRuleset(
        version=ruleset_dict["version"],
        default_decision=Decision(default_obj["decision"]),
        default_reason=ReasonCode(default_obj["reason"]),
        rules=(),
        enabled_facts=frozenset(),
    )
