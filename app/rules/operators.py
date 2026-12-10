"""Strict JSON-type rule operators per Rule Language Section 1.4."""

from typing import Any
import unicodedata

from app.models.rules import Operator
from app.utils.json_utils import is_strict_int


def _strict_json_equal(a: Any, b: Any) -> bool:
    """Strict equality between JSON primitives: bool != int, case-sensitive str."""
    if a is None or b is None:
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if is_strict_int(a) and is_strict_int(b):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return False


def _same_json_type(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool)
    if is_strict_int(a) and is_strict_int(b):
        return True
    if isinstance(a, str) and isinstance(b, str):
        return True
    return False


def _normalize_for_contains(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def evaluate_operator(op: Operator, fact_value: Any, expected_value: Any) -> bool:
    """Evaluate a leaf operator against a resolved fact value."""
    if op == Operator.IS_MISSING:
        return fact_value is None

    # Every operator except is_missing is false if fact is missing or null.
    if fact_value is None:
        return False

    if op == Operator.EQ:
        return _strict_json_equal(fact_value, expected_value)

    if op == Operator.NEQ:
        # Must be same JSON type as fact; type mismatch returns False!
        if not _same_json_type(fact_value, expected_value):
            return False
        return not _strict_json_equal(fact_value, expected_value)

    if op in (Operator.GT, Operator.GTE, Operator.LT, Operator.LTE):
        if not (is_strict_int(fact_value) and is_strict_int(expected_value)):
            return False
        if op == Operator.GT:
            return fact_value > expected_value
        if op == Operator.GTE:
            return fact_value >= expected_value
        if op == Operator.LT:
            return fact_value < expected_value
        return fact_value <= expected_value

    if op == Operator.IN:
        if not isinstance(expected_value, list):
            return False
        return any(_strict_json_equal(fact_value, elem) for elem in expected_value)

    if op == Operator.NOT_IN:
        if not isinstance(expected_value, list):
            return False
        return not any(_strict_json_equal(fact_value, elem) for elem in expected_value)

    if op == Operator.CONTAINS_ANY:
        if not isinstance(fact_value, str) or not isinstance(expected_value, list):
            return False
        if not expected_value:
            return False
        fact_norm = _normalize_for_contains(fact_value)
        for item in expected_value:
            if not isinstance(item, str):
                continue
            if _normalize_for_contains(item) in fact_norm:
                return True
        return False

    return False
