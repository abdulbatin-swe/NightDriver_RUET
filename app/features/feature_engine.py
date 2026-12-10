"""Feature computation engine over night history and current event."""

from datetime import timedelta
from typing import Any, Iterable

from app.features.fact_resolver import resolve_builtin_fact, resolve_event_field
from app.features.feature_registry import (
    BUILTIN_FACT_NAMES,
    FEATURE_REGISTRY,
    FeatureSpec,
)
from app.models.events import ValidatedEvent
from app.models.session import HistoryEntry, SessionState
from app.utils.json_utils import get_dotted_path, is_strict_number
from app.utils.timestamps import whole_minutes_between


def _extract_entry_key(entry: HistoryEntry, key_path: str) -> Any:
    if key_path == "account_id":
        return entry.account_id
    if key_path == "customer.id":
        return entry.customer_id
    if key_path == "device_id":
        return entry.device_id
    if key_path == "card_id":
        return entry.card_id
    if key_path == "counterparty.account_id":
        return entry.counterparty_account_id
    return get_dotted_path(entry.raw, key_path)


def compute_feature(
    session: SessionState,
    event: ValidatedEvent,
    spec: FeatureSpec,
) -> Any:
    """Compute one FeatureSpec for the given current event against session history."""
    current_key = get_dotted_path(event.raw, spec.key_path)
    if current_key is None:
        return None

    window_start = (
        event.ts - timedelta(minutes=spec.window_minutes)
        if spec.window_minutes is not None
        else None
    )

    matching: list[tuple[Any, dict[str, Any]]] = []

    # Iterate backwards over seq-ordered history for efficiency when windowed/latest
    for entry in reversed(session.history):
        if window_start is not None and entry.ts < window_start:
            break
        if entry.ts > event.ts:
            continue
        if entry.type not in spec.event_types:
            continue
        past_key = _extract_entry_key(entry, spec.key_path)
        if past_key is None or (type(past_key) is not type(current_key)) or past_key != current_key:
            continue
        if spec.predicate is not None and not spec.predicate(entry.raw):
            continue

        if spec.agg in ("latest", "mins_since"):
            if spec.agg == "mins_since":
                return whole_minutes_between(entry.ts, event.ts)
            if spec.target_path is None:
                return None
            return get_dotted_path(entry.raw, spec.target_path)

        matching.append((entry.ts, entry.raw))

    if spec.include_current:
        if event.type.value in spec.event_types:
            if spec.predicate is None or spec.predicate(event.raw):
                matching.append((event.ts, event.raw))

    if not matching:
        return spec.empty_value

    if spec.agg == "count":
        return len(matching)

    if spec.agg == "sum":
        total = 0
        for _, raw in matching:
            val = get_dotted_path(raw, spec.target_path) if spec.target_path else None
            if is_strict_number(val):
                total += val
        return total

    if spec.agg == "max":
        nums = []
        for _, raw in matching:
            val = get_dotted_path(raw, spec.target_path) if spec.target_path else None
            if is_strict_number(val):
                nums.append(val)
        return max(nums) if nums else spec.empty_value

    if spec.agg == "count_distinct":
        seen: set[tuple[type, Any]] = set()
        for _, raw in matching:
            val = get_dotted_path(raw, spec.target_path) if spec.target_path else None
            if val is not None:
                # Hashable primitives (str, int, bool)
                seen.add((type(val), val))
        return len(seen)

    return spec.empty_value


def compute_facts_for_event(
    session: SessionState,
    event: ValidatedEvent,
    fact_names: Iterable[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compute all facts referenced by enabled rules.

    Returns:
      - eval_facts: all requested facts (including event.* and missing/unknown) for rule evaluation
      - response_facts: strictly the built-in facts and features defined in the Keyword Table
        referenced by enabled rules (no event.*, no unknown non-table names).
    """
    eval_facts: dict[str, Any] = {}
    response_facts: dict[str, Any] = {}

    for name in fact_names:
        if name.startswith("event."):
            eval_facts[name] = resolve_event_field(event, name)
        elif name in BUILTIN_FACT_NAMES:
            val = resolve_builtin_fact(session, event, name)
            eval_facts[name] = val
            response_facts[name] = val
        elif name in FEATURE_REGISTRY:
            val = compute_feature(session, event, FEATURE_REGISTRY[name])
            eval_facts[name] = val
            response_facts[name] = val
        else:
            # Undefined keyword outside Keyword Table counts as missing
            eval_facts[name] = None

    return eval_facts, response_facts
