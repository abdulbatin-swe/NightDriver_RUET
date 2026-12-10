"""Ruleset lifecycle management for SESSION_START and RULES_UPDATE."""

from app.models.rules import CompiledRuleset
from app.models.session import SessionState
from app.rules.compiler import compile_ruleset


def get_all_referenced_facts(ruleset: CompiledRuleset) -> set[str]:
    """Return every fact name (including event.* and unknown.*) read by enabled rules."""
    facts: set[str] = set()
    for rule in ruleset.rules:
        if rule.enabled:
            facts.update(rule.referenced_facts)
    return facts


def update_session_ruleset(session: SessionState, ruleset_dict: dict) -> CompiledRuleset:
    """Compile and atomically replace the session's live ruleset.

    Raises RuleCompileError without mutating session.ruleset on failure.
    """
    compiled = compile_ruleset(ruleset_dict)
    session.ruleset = compiled
    return compiled
