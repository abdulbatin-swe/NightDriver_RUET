"""Complete registry of all built-in facts and features from Rule Language Section 2."""

from dataclasses import dataclass
from typing import Any, Callable

from app.utils.json_utils import get_dotted_path, is_strict_int

BUILTIN_FACT_NAMES: frozenset[str] = frozenset({
    "account.balance",
    "txn.hour",
    "txn.geo_is_home",
    "txn.amount_pct_of_monthly_avg",
    "counterparty.is_new",
    "counterparty.first_seen_days",
    "counterparty.confirmed_fraud",
    "counterparty.mins_since_beneficiary_add",
})


@dataclass(frozen=True)
class FeatureSpec:
    """Declarative specification for a single history-derived feature."""

    name: str
    event_types: frozenset[str]
    key_path: str
    window_minutes: int | None
    agg: str  # count | sum | max | count_distinct | latest | mins_since
    target_path: str | None = None
    include_current: bool = False
    empty_value: Any = 0
    predicate: Callable[[dict[str, Any]], bool] | None = None


def _amt_ge_10000(raw: dict[str, Any]) -> bool:
    amt = raw.get("amount")
    return is_strict_int(amt) and amt >= 10000


def _amt_le_100(raw: dict[str, Any]) -> bool:
    amt = raw.get("amount")
    return is_strict_int(amt) and amt <= 100


def _login_failed(raw: dict[str, Any]) -> bool:
    return raw.get("success") is False


def _login_succeeded(raw: dict[str, Any]) -> bool:
    return raw.get("success") is True


def _cp_first_seen_missing(raw: dict[str, Any]) -> bool:
    return get_dotted_path(raw, "counterparty.first_seen") is None


OUT_TYPES = frozenset({"TRANSFER", "MFS_CASHOUT", "CARD_TXN", "BILL_PAY"})


def _build_feature_registry() -> dict[str, FeatureSpec]:
    specs: list[FeatureSpec] = [
        FeatureSpec(
            name="f.agents_90m",
            event_types=frozenset({"MFS_CASHOUT"}),
            key_path="account_id",
            window_minutes=90,
            agg="count_distinct",
            target_path="agent_id",
            include_current=True,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.bills_20m",
            event_types=frozenset({"BILL_PAY"}),
            key_path="account_id",
            window_minutes=20,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.card_30m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=30,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.card_cnt_5m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=5,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.card_count_10m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=10,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.card_max_120m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=120,
            agg="max",
            target_path="amount",
            include_current=True,
            empty_value=None,
        ),
        FeatureSpec(
            name="f.card_max_30m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=30,
            agg="max",
            target_path="amount",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.card_txn_15m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=15,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.cash_count_60m",
            event_types=frozenset({"MFS_CASHOUT"}),
            key_path="customer.id",
            window_minutes=60,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.cash_max_45m",
            event_types=frozenset({"MFS_CASHOUT"}),
            key_path="account_id",
            window_minutes=45,
            agg="max",
            target_path="amount",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.cashouts_10m",
            event_types=frozenset({"MFS_CASHOUT"}),
            key_path="account_id",
            window_minutes=10,
            agg="count",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.cp_senders_30m",
            event_types=frozenset({"TRANSFER"}),
            key_path="counterparty.account_id",
            window_minutes=30,
            agg="count_distinct",
            target_path="account_id",
            include_current=True,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.cust_amt_60m",
            event_types=frozenset({"TRANSFER", "LOGIN"}),
            key_path="customer.id",
            window_minutes=60,
            agg="sum",
            target_path="amount",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.dev_big_60m",
            event_types=frozenset({"TRANSFER", "MFS_CASHOUT"}),
            key_path="device_id",
            window_minutes=60,
            agg="count",
            predicate=_amt_ge_10000,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.dev_fail_30m",
            event_types=frozenset({"LOGIN"}),
            key_path="device_id",
            window_minutes=30,
            agg="count",
            predicate=_login_failed,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.dev_people_60m",
            event_types=frozenset({"LOGIN", "TRANSFER"}),
            key_path="device_id",
            window_minutes=60,
            agg="count_distinct",
            target_path="customer.id",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.devices_60m",
            event_types=frozenset({"LOGIN"}),
            key_path="customer.id",
            window_minutes=60,
            agg="count_distinct",
            target_path="device_id",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.failed_25m",
            event_types=frozenset({"LOGIN"}),
            key_path="customer.id",
            window_minutes=25,
            agg="count",
            predicate=_login_failed,
            empty_value=0,
        ),
        *(
            FeatureSpec(
                name=f"f.failed_logins_{w}m",
                event_types=frozenset({"LOGIN"}),
                key_path="customer.id",
                window_minutes=w,
                agg="count",
                predicate=_login_failed,
                empty_value=0,
            )
            for w in (20, 30, 45, 60)
        ),
        FeatureSpec(
            name="f.last_memo",
            event_types=frozenset({"TRANSFER"}),
            key_path="account_id",
            window_minutes=None,
            agg="latest",
            target_path="memo",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.last_out_memo",
            event_types=frozenset({"TRANSFER", "MFS_CASHOUT"}),
            key_path="account_id",
            window_minutes=None,
            agg="latest",
            target_path="memo",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.last_reset_method",
            event_types=frozenset({"PASSWORD_RESET"}),
            key_path="customer.id",
            window_minutes=None,
            agg="latest",
            target_path="method",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.mins_since_device_change",
            event_types=frozenset({"DEVICE_CHANGE"}),
            key_path="customer.id",
            window_minutes=None,
            agg="mins_since",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.mins_since_fail",
            event_types=frozenset({"LOGIN"}),
            key_path="customer.id",
            window_minutes=None,
            agg="mins_since",
            predicate=_login_failed,
            empty_value=None,
        ),
        FeatureSpec(
            name="f.mins_since_login",
            event_types=frozenset({"LOGIN"}),
            key_path="customer.id",
            window_minutes=None,
            agg="mins_since",
            predicate=_login_succeeded,
            empty_value=None,
        ),
        FeatureSpec(
            name="f.mins_since_out",
            event_types=OUT_TYPES,
            key_path="account_id",
            window_minutes=None,
            agg="mins_since",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.mins_since_reset",
            event_types=frozenset({"PASSWORD_RESET"}),
            key_path="customer.id",
            window_minutes=None,
            agg="mins_since",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.mins_since_sim_swap",
            event_types=frozenset({"SIM_SWAP"}),
            key_path="customer.id",
            window_minutes=None,
            agg="mins_since",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.new_device",
            event_types=frozenset({"DEVICE_CHANGE"}),
            key_path="customer.id",
            window_minutes=None,
            agg="latest",
            target_path="new_device_id",
            empty_value=None,
        ),
        FeatureSpec(
            name="f.out_cnt_60m",
            event_types=OUT_TYPES,
            key_path="account_id",
            window_minutes=60,
            agg="count",
            empty_value=0,
        ),
        *(
            FeatureSpec(
                name=f"f.out_count_{w}m",
                event_types=OUT_TYPES,
                key_path="account_id",
                window_minutes=w,
                agg="count",
                empty_value=0,
            )
            for w in (10, 15, 20, 25, 30)
        ),
        FeatureSpec(
            name="f.out_new_sum_90m",
            event_types=frozenset({"TRANSFER"}),
            key_path="account_id",
            window_minutes=90,
            agg="sum",
            target_path="amount",
            predicate=_cp_first_seen_missing,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.out_sum_30m_inc",
            event_types=OUT_TYPES,
            key_path="account_id",
            window_minutes=30,
            agg="sum",
            target_path="amount",
            include_current=True,
            empty_value=0,
        ),
        *(
            FeatureSpec(
                name=f"f.out_sum_{w}m",
                event_types=OUT_TYPES,
                key_path="account_id",
                window_minutes=w,
                agg="sum",
                target_path="amount",
                empty_value=0,
            )
            for w in (15, 30, 60, 90)
        ),
        FeatureSpec(
            name="f.payers_60m",
            event_types=frozenset({"TRANSFER"}),
            key_path="counterparty.account_id",
            window_minutes=60,
            agg="count_distinct",
            target_path="account_id",
            empty_value=0,
        ),
        FeatureSpec(
            name="f.senders_15m",
            event_types=frozenset({"TRANSFER"}),
            key_path="counterparty.account_id",
            window_minutes=15,
            agg="count_distinct",
            target_path="account_id",
            include_current=True,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.senders_to_cp_60m",
            event_types=frozenset({"TRANSFER"}),
            key_path="counterparty.account_id",
            window_minutes=60,
            agg="count_distinct",
            target_path="account_id",
            include_current=True,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.small_card_10m",
            event_types=frozenset({"CARD_TXN"}),
            key_path="card_id",
            window_minutes=10,
            agg="count",
            predicate=_amt_le_100,
            empty_value=0,
        ),
        FeatureSpec(
            name="f.tr_max_60m",
            event_types=frozenset({"TRANSFER"}),
            key_path="account_id",
            window_minutes=60,
            agg="max",
            target_path="amount",
            empty_value=None,
        ),
    ]
    return {s.name: s for s in specs}


FEATURE_REGISTRY: dict[str, FeatureSpec] = _build_feature_registry()
KNOWN_RESPONSE_FACT_NAMES: frozenset[str] = BUILTIN_FACT_NAMES | frozenset(FEATURE_REGISTRY.keys())
