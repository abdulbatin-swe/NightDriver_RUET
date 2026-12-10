"""JSON canonicalization and strict-type comparison utilities."""

import json
from typing import Any


def canonicalize_payload(payload: dict[str, Any]) -> str:
    """Produce a deterministic canonical JSON string for payload equality checks.

    Distinguishes int vs bool (JSON true/false vs 1/0) and ignores dict key order.
    """
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def is_strict_int(value: Any) -> bool:
    """Return True iff value is an integer and NOT a boolean."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_strict_number(value: Any) -> bool:
    """Return True iff value is an int or float and NOT a boolean."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def get_dotted_path(obj: dict[str, Any], path: str) -> Any:
    """Resolve a dotted path on a JSON object, returning None if any segment is missing."""
    current: Any = obj
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current
