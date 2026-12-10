from app.models.rules import (
    AllCondition,
    AnyCondition,
    Decision,
    LeafCondition,
    NotCondition,
    Operator,
)
from app.rules.compiler import compile_ruleset
from app.rules.evaluator import evaluate_ruleset
from app.rules.operators import evaluate_operator


def test_all_operators_and_strict_type_checks() -> None:
    # eq / neq strict types (bool != int, case-sensitive str)
    assert evaluate_operator(Operator.EQ, True, True) is True
    assert evaluate_operator(Operator.EQ, True, 1) is False
    assert evaluate_operator(Operator.NEQ, True, 1) is False  # type mismatch -> False
    assert evaluate_operator(Operator.EQ, "Dhaka", "dhaka") is False
    assert evaluate_operator(Operator.EQ, "Dhaka", "Dhaka") is True
    assert evaluate_operator(Operator.NEQ, "Dhaka", "Rajshahi") is True
    assert evaluate_operator(Operator.NEQ, None, "Dhaka") is False

    # gt / gte / lt / lte
    assert evaluate_operator(Operator.GT, 10, 5) is True
    assert evaluate_operator(Operator.GT, True, 0) is False  # bool is not numeric
    assert evaluate_operator(Operator.GTE, 10, 10) is True
    assert evaluate_operator(Operator.LT, 5, 10) is True
    assert evaluate_operator(Operator.LTE, None, 10) is False

    # in / not_in
    assert evaluate_operator(Operator.IN, "RTGS", ["NPSB", "RTGS"]) is True
    assert evaluate_operator(Operator.IN, True, [1, 2]) is False
    assert evaluate_operator(Operator.IN, "RTGS", []) is False
    assert evaluate_operator(Operator.NOT_IN, "RTGS", []) is True
    assert evaluate_operator(Operator.NOT_IN, None, []) is False

    # contains_any (NFC + lower-case, empty array false, empty string matches present str)
    assert evaluate_operator(Operator.CONTAINS_ANY, "Invest BONUS!", ["bonus", "prize"]) is True
    assert evaluate_operator(Operator.CONTAINS_ANY, "hello", []) is False
    assert evaluate_operator(Operator.CONTAINS_ANY, "hello", [""]) is True
    assert evaluate_operator(Operator.CONTAINS_ANY, 123, ["1"]) is False
    assert evaluate_operator(Operator.CONTAINS_ANY, None, ["a"]) is False

    # NFC normalization check (composed vs decomposed e + combining acute)
    assert evaluate_operator(Operator.CONTAINS_ANY, "cafe\u0301", ["caf\u00e9"]) is True

    # is_missing
    assert evaluate_operator(Operator.IS_MISSING, None, None) is True
    assert evaluate_operator(Operator.IS_MISSING, "", None) is False
    assert evaluate_operator(Operator.IS_MISSING, 0, None) is False


def test_compile_night0_wordings_and_nested_logic() -> None:
    rs = compile_ruleset({
        "version": "R-2",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": [
            {
                "id": "R-ATO-02",
                "priority": 10,
                "enabled": True,
                "text": (
                    "Decline it as an account takeover and freeze the account when three things come together: "
                    "the customer's latest SIM swap was 60 minutes ago or less, "
                    "it's a transfer to a payee this customer has never paid before, "
                    "and either the amount is at least 50000 Taka or this account already made at least 1 outgoing payment "
                    "(a transfer, MFS cash-out, card payment or bill payment) in the 10 minutes before this one. "
                    "Once that matches, don't check any further rules."
                ),
            },
            {
                "id": "R-ATO-03",
                "priority": 20,
                "enabled": True,
                "text": (
                    "If the customer has failed to log in 2 or more times in the 45 minutes before this event, "
                    "and their SIM was swapped 60 minutes ago or less, "
                    "hold it for the analysts as an account takeover, and keep checking the rest."
                ),
            },
        ],
    })
    assert len(rs.rules) == 2
    r1 = rs.rules[0]
    assert r1.id == "R-ATO-02"
    assert r1.then.decision == Decision.DECLINE
    assert r1.then.freeze is True
    assert r1.stop is True
    assert isinstance(r1.when, AllCondition)
    assert len(r1.when.children) == 3
    assert isinstance(r1.when.children[2], AnyCondition)

    # Evaluate when R-ATO-02 does NOT match and R-ATO-03 DOES match
    decision, reasons, matched, freeze = evaluate_ruleset(
        rs,
        {
            "f.mins_since_sim_swap": 15,
            "counterparty.is_new": True,
            "event.amount": 15000,
            "f.out_count_10m": 0,
            "f.failed_logins_45m": 2,
        },
    )
    assert decision == Decision.HOLD
    assert reasons == ["ACCOUNT_TAKEOVER"]
    assert matched == ["R-ATO-03"]
    assert freeze is False


def test_priority_tie_breaking_disabled_and_not_over_missing() -> None:
    rs = compile_ruleset({
        "version": "R-TIE",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": [
            {
                "id": "R-B",
                "priority": 10,
                "enabled": True,
                "text": "If it is not the case that the memo contains any of these, ignoring case: \"safe\", then hold it for the analysts as mule activity, and keep checking the rest.",
            },
            {
                "id": "R-A",
                "priority": 10,
                "enabled": True,
                "text": "If the amount is more than 1000 Taka, then hold it for the analysts as card testing, and keep checking the rest.",
            },
            {
                "id": "R-DISABLED",
                "priority": 1,
                "enabled": False,
                "text": "If the amount is more than 1 Taka, then decline it as card testing, and don't check any further rules.",
            },
        ],
    })
    # R-DISABLED skipped; R-A < R-B by id code-point order; missing memo -> contains_any is false -> not makes true!
    decision, reasons, matched, _ = evaluate_ruleset(
        rs,
        {"event.amount": 5000, "event.memo": None},
    )
    assert decision == Decision.HOLD
    assert matched == ["R-A", "R-B"]
    assert reasons == ["CARD_TESTING", "MULE_ACTIVITY"]


def test_undefined_feature_evaluates_as_missing_and_empty_groups() -> None:
    rs = compile_ruleset({
        "version": "R-MISC",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": [
            {
                "id": "R-UNK",
                "priority": 10,
                "enabled": True,
                "text": "If the customer's risk score is more than 80, then decline it as mule activity, and don't check any further rules.",
            },
            {
                "id": "R-EMPTY-ALL",
                "priority": 20,
                "enabled": True,
                "text": "If all of an empty list of conditions are met, which is always true, then hold it for the analysts with no fraud reason, and keep checking the rest.",
            },
        ],
    })
    assert "unknown.the_customer_s_risk_score" not in rs.enabled_facts
    decision, reasons, matched, _ = evaluate_ruleset(rs, {})
    assert decision == Decision.HOLD
    assert matched == ["R-EMPTY-ALL"]
    assert reasons == ["NONE"]


def test_lists_typed_values_and_is_missing_compilation() -> None:
    rs = compile_ruleset({
        "version": "R-LIST",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": [
            {
                "id": "R-1",
                "priority": 10,
                "enabled": True,
                "text": (
                    "If the rail is one of these: \"NPSB\", \"RTGS\", "
                    "and the merchant's country is none of these: \"BD\", "
                    "and the memo is missing or null, "
                    "and whether the payee is new is equal to the number 1, "
                    "then decline it as card testing, and keep checking the rest."
                ),
            }
        ],
    })
    cond = rs.rules[0].when
    assert isinstance(cond, AllCondition)
    assert cond.children[0] == LeafCondition("event.rail", Operator.IN, ["NPSB", "RTGS"])
    assert cond.children[1] == LeafCondition("event.merchant.country", Operator.NOT_IN, ["BD"])
    assert cond.children[2] == LeafCondition("event.memo", Operator.IS_MISSING, None)
    assert cond.children[3] == LeafCondition("counterparty.is_new", Operator.EQ, 1)


def test_additional_rule_conventions_and_paren_include_current() -> None:
    rs = compile_ruleset({
        "version": "R-EXTRA",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": [
            {
                "id": "R-SCAM",
                "priority": 10,
                "enabled": True,
                "text": (
                    "If the customer's segment is elderly customers, "
                    "and the sum of amounts of outgoing payments (transfers, MFS cash-outs, card payments or bill payments) "
                    "from the same account in the 30 minutes before this one (the current event also counts) is 50000 Taka or more, "
                    "and the customer added this payee as a beneficiary 15 minutes ago or less, "
                    "then hold it for the analysts as a social engineering scam, and keep checking the rest."
                ),
            },
            {
                "id": "R-DORMANT",
                "priority": 20,
                "enabled": True,
                "text": (
                    "Decline it as a dormant reactivation when all of these: "
                    "the days since the customer was last active before tonight is at least 90, "
                    "the hour in Dhaka is less than 5, "
                    "and the transaction is not in the customer's home city. "
                    "Once that matches, don't check any further rules."
                ),
            },
        ],
    })
    assert "f.out_sum_30m_inc" in rs.enabled_facts
    assert "counterparty.mins_since_beneficiary_add" in rs.enabled_facts
    assert "txn.hour" in rs.enabled_facts
    assert "txn.geo_is_home" in rs.enabled_facts
    assert rs.rules[0].then.reason.value == "SOCIAL_ENGINEERING_SCAM"
    assert rs.rules[1].then.reason.value == "DORMANT_REACTIVATION"


def test_keyword_table_success_equals_false_and_first_paid_phrasings() -> None:
    rs = compile_ruleset({
        "version": "R-KW",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": [
            {
                "id": "R-DEV-FAIL",
                "priority": 10,
                "enabled": True,
                "text": (
                    "If the number of earlier logins of the same device whose success equals false in the 30 minutes before this event is 2 or more, "
                    "and the sum of amounts over earlier transfers of the same account whose date this customer first paid this payee is missing or null in the 90 minutes before this event is 10000 Taka or more, "
                    "then decline it as account takeover, and don't check any further rules."
                ),
            }
        ],
    })
    assert "f.dev_fail_30m" in rs.enabled_facts
    assert "f.out_new_sum_90m" in rs.enabled_facts


