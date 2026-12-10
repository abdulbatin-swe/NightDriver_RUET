"""Strict request validation matching Problem Statement Sections 7 and 8.4."""

from datetime import date
from typing import Any

from app.models.events import (
    AGE_BANDS,
    CARD_ENTRY_MODES,
    CUSTOMER_SEGMENTS,
    MONEY_EVENT_TYPES,
    TRANSFER_RAILS,
    VERDICT_VALUES,
    EventType,
    ValidatedEvent,
)
from app.models.rules import RULE_DECISIONS, RULE_REASON_CODES
from app.utils.json_utils import canonicalize_payload, is_strict_int
from app.utils.timestamps import parse_date_yyyy_mm_dd, parse_dhaka_timestamp


class ValidationError(Exception):
    """Raised when an incoming request violates schema or state preconditions."""

    def __init__(self, status_code: int, error_code: str) -> None:
        super().__init__(error_code)
        self.status_code = status_code
        self.error_code = error_code


def _require_key(obj: dict[str, Any], key: str) -> Any:
    if key not in obj or obj[key] is None:
        raise ValidationError(400, "MISSING_FIELD")
    return obj[key]


def _require_str(obj: dict[str, Any], key: str, *, non_empty: bool = False) -> str:
    val = _require_key(obj, key)
    if not isinstance(val, str):
        raise ValidationError(400, "INVALID_FIELD")
    if non_empty and not val:
        raise ValidationError(400, "INVALID_FIELD")
    return val


def _require_int(obj: dict[str, Any], key: str, *, min_value: int | None = None) -> int:
    val = _require_key(obj, key)
    if not is_strict_int(val):
        raise ValidationError(400, "INVALID_FIELD")
    if min_value is not None and val < min_value:
        raise ValidationError(400, "INVALID_FIELD")
    return val


def _require_bool(obj: dict[str, Any], key: str) -> bool:
    val = _require_key(obj, key)
    if not isinstance(val, bool):
        raise ValidationError(400, "INVALID_FIELD")
    return val


def _require_dict(obj: dict[str, Any], key: str) -> dict[str, Any]:
    val = _require_key(obj, key)
    if not isinstance(val, dict):
        raise ValidationError(400, "INVALID_FIELD")
    return val


def _validate_customer(raw: dict[str, Any]) -> None:
    cust = _require_dict(raw, "customer")
    _require_str(cust, "id", non_empty=True)
    segment = _require_str(cust, "segment")
    if segment not in CUSTOMER_SEGMENTS:
        raise ValidationError(400, "INVALID_FIELD")
    age_band = _require_str(cust, "age_band")
    if age_band not in AGE_BANDS:
        raise ValidationError(400, "INVALID_FIELD")
    _require_int(cust, "account_age_days", min_value=0)
    _require_int(cust, "last_active_days", min_value=0)
    _require_int(cust, "avg_monthly_out", min_value=0)
    _require_str(cust, "home_geo")


def _validate_ruleset(rules_obj: dict[str, Any]) -> None:
    _require_str(rules_obj, "version")
    default_obj = _require_dict(rules_obj, "default")
    default_decision = _require_str(default_obj, "decision")
    if default_decision not in RULE_DECISIONS:
        raise ValidationError(400, "INVALID_FIELD")
    default_reason = _require_str(default_obj, "reason")
    if default_reason not in RULE_REASON_CODES:
        raise ValidationError(400, "INVALID_FIELD")

    rules_list = _require_key(rules_obj, "rules")
    if not isinstance(rules_list, list):
        raise ValidationError(400, "INVALID_FIELD")
    for item in rules_list:
        if not isinstance(item, dict):
            raise ValidationError(400, "INVALID_FIELD")
        _require_str(item, "id", non_empty=True)
        _require_int(item, "priority")
        _require_bool(item, "enabled")
        _require_str(item, "text")


def _validate_config(config_obj: dict[str, Any]) -> None:
    night_start = _require_str(config_obj, "night_start")
    night_end = _require_str(config_obj, "night_end")
    try:
        parse_dhaka_timestamp(night_start)
        parse_dhaka_timestamp(night_end)
    except ValueError as exc:
        raise ValidationError(400, "INVALID_FIELD") from exc

    _require_int(config_obj, "hold_capacity_per_hour", min_value=0)
    _require_int(config_obj, "gap_timeout_ms", min_value=0)

    accounts = _require_key(config_obj, "accounts")
    if not isinstance(accounts, list):
        raise ValidationError(400, "INVALID_FIELD")
    for acc in accounts:
        if not isinstance(acc, dict):
            raise ValidationError(400, "INVALID_FIELD")
        _require_str(acc, "account_id", non_empty=True)
        _require_str(acc, "customer_id", non_empty=True)
        _require_int(acc, "balance", min_value=0)

    rules_obj = _require_dict(config_obj, "rules")
    _validate_ruleset(rules_obj)


def _validate_optional_memo(raw: dict[str, Any]) -> None:
    if "memo" in raw and raw["memo"] is not None:
        if not isinstance(raw["memo"], str):
            raise ValidationError(400, "INVALID_FIELD")


def validate_event_payload(raw: Any) -> ValidatedEvent:
    """Validate envelope and type-specific fields of a parsed JSON object."""
    if not isinstance(raw, dict):
        raise ValidationError(400, "MALFORMED_JSON")

    # Envelope required fields
    session_id = _require_str(raw, "session_id", non_empty=True)
    seq = _require_int(raw, "seq", min_value=1)
    type_str = _require_str(raw, "type", non_empty=True)

    try:
        event_type = EventType(type_str)
    except ValueError as exc:
        raise ValidationError(400, "UNKNOWN_TYPE") from exc

    ts_raw = _require_str(raw, "ts")
    received_at_raw = _require_str(raw, "received_at")
    try:
        ts = parse_dhaka_timestamp(ts_raw)
        received_at = parse_dhaka_timestamp(received_at_raw)
    except ValueError as exc:
        raise ValidationError(400, "INVALID_FIELD") from exc

    parsed_first_seen: date | None = None

    # Type-specific validation
    if event_type == EventType.SESSION_START:
        config_obj = _require_dict(raw, "config")
        _validate_config(config_obj)
    elif event_type == EventType.SESSION_END:
        pass
    elif event_type == EventType.LOGIN:
        _validate_customer(raw)
        _require_str(raw, "device_id")
        _require_str(raw, "geo")
        _require_bool(raw, "success")
    elif event_type == EventType.SIM_SWAP:
        _validate_customer(raw)
    elif event_type == EventType.DEVICE_CHANGE:
        _validate_customer(raw)
        _require_str(raw, "old_device_id")
        _require_str(raw, "new_device_id")
    elif event_type == EventType.PASSWORD_RESET:
        _validate_customer(raw)
        _require_str(raw, "device_id")
        _require_str(raw, "method")
    elif event_type == EventType.BENEFICIARY_ADD:
        _validate_customer(raw)
        ben = _require_dict(raw, "beneficiary")
        _require_str(ben, "account_id")
        _require_str(ben, "bank")
        _require_str(ben, "name")
    elif event_type == EventType.TRANSFER:
        _validate_customer(raw)
        _require_str(raw, "account_id", non_empty=True)
        _require_int(raw, "amount", min_value=1)
        rail = _require_str(raw, "rail")
        if rail not in TRANSFER_RAILS:
            raise ValidationError(400, "INVALID_FIELD")
        _require_str(raw, "device_id")
        _require_str(raw, "geo")
        cp = _require_dict(raw, "counterparty")
        _require_str(cp, "account_id")
        _require_str(cp, "bank")
        _require_str(cp, "name")
        if "first_seen" not in cp:
            raise ValidationError(400, "MISSING_FIELD")
        if cp["first_seen"] is not None:
            if not isinstance(cp["first_seen"], str):
                raise ValidationError(400, "INVALID_FIELD")
            try:
                parsed_first_seen = parse_date_yyyy_mm_dd(cp["first_seen"])
            except ValueError as exc:
                raise ValidationError(400, "INVALID_FIELD") from exc
        _validate_optional_memo(raw)
    elif event_type == EventType.MFS_CASHOUT:
        _validate_customer(raw)
        _require_str(raw, "account_id", non_empty=True)
        _require_int(raw, "amount", min_value=1)
        _require_str(raw, "agent_id")
        _require_str(raw, "geo")
        _validate_optional_memo(raw)
    elif event_type == EventType.CARD_TXN:
        _validate_customer(raw)
        _require_str(raw, "account_id", non_empty=True)
        _require_int(raw, "amount", min_value=1)
        _require_str(raw, "card_id")
        merchant = _require_dict(raw, "merchant")
        _require_str(merchant, "id")
        _require_str(merchant, "category")
        _require_str(merchant, "country")
        entry_mode = _require_str(raw, "entry_mode")
        if entry_mode not in CARD_ENTRY_MODES:
            raise ValidationError(400, "INVALID_FIELD")
    elif event_type == EventType.BILL_PAY:
        _validate_customer(raw)
        _require_str(raw, "account_id", non_empty=True)
        _require_int(raw, "amount", min_value=1)
        _require_str(raw, "biller_category")
    elif event_type == EventType.SALARY_CREDIT:
        _validate_customer(raw)
        _require_str(raw, "account_id", non_empty=True)
        _require_int(raw, "amount", min_value=1)
        _require_str(raw, "source")
    elif event_type == EventType.REMITTANCE_IN:
        _validate_customer(raw)
        _require_str(raw, "account_id", non_empty=True)
        _require_int(raw, "amount", min_value=1)
        _require_str(raw, "source_country")
    elif event_type == EventType.RULES_UPDATE:
        rules_obj = _require_dict(raw, "rules")
        _validate_ruleset(rules_obj)
    elif event_type == EventType.ANALYST_VERDICT:
        _require_int(raw, "ref_seq", min_value=1)
        verdict = _require_str(raw, "verdict")
        if verdict not in VERDICT_VALUES:
            raise ValidationError(400, "INVALID_FIELD")

    return ValidatedEvent(
        session_id=session_id,
        seq=seq,
        type=event_type,
        ts=ts,
        received_at=received_at,
        raw=raw,
        canonical_payload=canonicalize_payload(raw),
        parsed_first_seen=parsed_first_seen,
    )


def validate_account_membership(event: ValidatedEvent, account_ids: set[str]) -> None:
    """Validate that money events reference known config.accounts."""
    if event.type.value in MONEY_EVENT_TYPES:
        account_id = event.raw["account_id"]
        if account_id not in account_ids:
            raise ValidationError(400, "UNKNOWN_ACCOUNT")
        if event.type == EventType.TRANSFER and event.raw["rail"] == "INTERNAL":
            cp_acc = event.raw["counterparty"]["account_id"]
            if cp_acc not in account_ids:
                raise ValidationError(400, "UNKNOWN_ACCOUNT")
