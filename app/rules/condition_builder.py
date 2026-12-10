"""Condition tree parser and fact/operator/value builder for Rule Language Section 1.7."""

import re
from typing import Any

from app.features.feature_registry import FEATURE_REGISTRY
from app.models.rules import (
    AllCondition,
    AnyCondition,
    Condition,
    LeafCondition,
    NotCondition,
    Operator,
)
from app.rules.parser import (
    QuoteMask,
    RuleCompileError,
    parse_value_list,
    parse_value_token,
)
from app.rules.rule_conventions import (
    AGE_BAND_PHRASES,
    ENTRY_MODE_PHRASES,
    EVENT_TYPE_PHRASES,
    RAIL_PHRASES,
    SEGMENT_PHRASES,
)


def _strip_parens_text(text: str) -> str:
    """Remove parenthetical clarifications like (transfers, MFS cash-outs, ...) for keyword matching."""
    return re.sub(r"\([^)]*\)", " ", text)


def _extract_window_minutes(text: str) -> int | None:
    m = re.search(r"(\d+)\s*minutes?", text, flags=re.IGNORECASE)
    return int(m.group(1)) if m else None


def _identify_fact(subject: str) -> str:
    """Map a natural-language subject phrase to a Keyword Table fact or unknown.<slug>."""
    raw_low = subject.lower()
    low = _strip_parens_text(raw_low)
    low = re.sub(r"\s+", " ", low).strip()
    win = _extract_window_minutes(low)

    # 1. Explicit "minutes since ..." or "... minutes ago" features
    if "sim swap" in low or "sim was swapped" in low or "sim card was replaced" in low:
        return "f.mins_since_sim_swap"

    if "beneficiary" in low and ("added" in low or "add" in low or "saved" in low) and "minute" in low:
        return "counterparty.mins_since_beneficiary_add"

    if "device change" in low or "moved the account from an old device" in low or "device was changed" in low:
        if "minute" in low or "since" in low or "ago" in low:
            return "f.mins_since_device_change"
        if "old" in low or "before" in low:
            return "event.old_device_id"
        if "latest" in low or "earlier" in low:
            return "f.new_device"
        return "event.new_device_id"

    if "password reset" in low or "password was reset" in low or "reset method" in low:
        if "method" in low or "how" in low:
            if "latest" in low or "earlier" in low or "last" in low:
                return "f.last_reset_method"
            return "event.method"
        if "minute" in low or "since" in low or "ago" in low:
            return "f.mins_since_reset"

    # 2. Largest / max features
    if any(w in low for w in ("largest", "maximum", "max ", "biggest")):
        if "card" in low:
            if win == 120:
                return "f.card_max_120m"
            if win == 30:
                return "f.card_max_30m"
            return f"unknown.card_max_{win}m"
        if "cash-out" in low or "cashout" in low or "mfs" in low:
            if win == 45:
                return "f.cash_max_45m"
            return f"unknown.cash_max_{win}m"
        if "transfer" in low:
            if win == 60:
                return "f.tr_max_60m"
            return f"unknown.tr_max_{win}m"

    # 3. Latest memo features
    if "memo" in low:
        if "latest" in low or "earlier" in low or "last" in low or "previous" in low:
            if "cash-out" in low or "cashout" in low or "mfs" in low or "outgoing" in low:
                return "f.last_out_memo"
            return "f.last_memo"
        return "event.memo"

    # 4. Sum / total amount features
    if any(w in low for w in ("sum", "total amount", "total value")):
        if (
            "never paid" in low
            or "new payee" in low
            or "first_seen" in low
            or "first seen" in low
            or "first paid" in low
        ):
            if win == 90:
                return "f.out_new_sum_90m"
            return f"unknown.out_new_sum_{win}m"
        if "transfers or logins" in low or "transfer or login" in low or (
            "customer" in low and "login" in low
        ):
            if win == 60:
                return "f.cust_amt_60m"
            return f"unknown.cust_amt_{win}m"
        if "outgoing" in low or "transfers, mfs" in raw_low:
            includes_current = any(
                k in raw_low
                for k in (
                    "also counts",
                    "including this",
                    "including the current",
                    "this one counts",
                    "this event counts",
                )
            )
            if win == 30 and includes_current:
                return "f.out_sum_30m_inc"
            if win in (15, 30, 60, 90):
                return f"f.out_sum_{win}m"
            return f"unknown.out_sum_{win}m"

    # 5. Distinct-count features ("number of different ...")
    if "different" in low or "distinct" in low or "unique" in low:
        if "agent" in low:
            if win == 90:
                return "f.agents_90m"
            return f"unknown.agents_{win}m"
        if "device" in low and "login" in low and "customer" in low:
            if win == 60:
                return "f.devices_60m"
            return f"unknown.devices_{win}m"
        if ("customer" in low or "people" in low) and "device" in low:
            if win == 60:
                return "f.dev_people_60m"
            return f"unknown.dev_people_{win}m"
        if "payee" in low or "sender" in low or "payer" in low or "sending account" in low:
            includes_current = any(
                k in raw_low
                for k in (
                    "also counts",
                    "including this",
                    "including the current",
                    "this one counts",
                    "this event counts",
                )
            )
            if win == 15:
                return "f.senders_15m"
            if win == 30:
                return "f.cp_senders_30m"
            if win == 60:
                if includes_current or "sender" in low:
                    return "f.senders_to_cp_60m"
                return "f.payers_60m"
            return f"unknown.cp_senders_{win}m"

    # 6. Minutes since login / fail / out (only when measuring elapsed minutes, not counts in a window)
    is_elapsed_mins = (
        "number of" not in low
        and "how many" not in low
        and ("since" in low or "ago" in low or "from the latest" in low or "passed" in low)
    )
    if is_elapsed_mins and ("login" in low or "log in" in low):
        if "fail" in low or "unsuccessful" in low or "equals false" in low or "is false" in low:
            return "f.mins_since_fail"
        if (
            "succeed" in low
            or "successful" in low
            or "worked" in low
            or "equals true" in low
            or "is true" in low
            or "latest" in low
        ):
            return "f.mins_since_login"

    if is_elapsed_mins and "outgoing" in low:
        return "f.mins_since_out"

    # 7. Count features in windows
    if "bill payment" in low and win is not None:
        return "f.bills_20m" if win == 20 else f"unknown.bills_{win}m"

    if "card payment" in low and win is not None:
        if "100" in low or "small" in low:
            return "f.small_card_10m" if win == 10 else f"unknown.small_card_{win}m"
        mapping = {5: "f.card_cnt_5m", 10: "f.card_count_10m", 15: "f.card_txn_15m", 30: "f.card_30m"}
        return mapping.get(win, f"unknown.card_count_{win}m")

    if ("mfs cash-out" in low or "mfs cashout" in low or "cash-out" in low) and "10000" not in low and win is not None:
        if "customer" in low and win == 60:
            return "f.cash_count_60m"
        if win == 10:
            return "f.cashouts_10m"
        return f"unknown.cashouts_{win}m"

    if ("10000" in low or "big" in low) and "device" in low and win is not None:
        return "f.dev_big_60m" if win == 60 else f"unknown.dev_big_{win}m"

    if (
        "failed" in low
        or "fail" in low
        or "unsuccessful" in low
        or "equals false" in low
        or "is false" in low
    ) and ("login" in low or "log in" in low) and win is not None:
        if "same device" in low or "this device" in low or "on the device" in low:
            return "f.dev_fail_30m" if win == 30 else f"unknown.dev_fail_{win}m"
        if win == 25:
            return "f.failed_25m"
        if win in (20, 30, 45, 60):
            return f"f.failed_logins_{win}m"
        return f"unknown.failed_logins_{win}m"

    if ("outgoing" in low or "transfers, mfs" in raw_low) and win is not None:
        if win == 60:
            return "f.out_cnt_60m"
        if win in (10, 15, 20, 25, 30):
            return f"f.out_count_{win}m"
        return f"unknown.out_count_{win}m"

    # 8. Built-in facts
    if "available balance" in low or "account balance" in low or "could still spend" in low or "balance just before" in low:
        return "account.balance"

    if "hour" in low and ("dhaka" in low or "clock" in low or "event happened" in low or "transaction" in low):
        return "txn.hour"

    if ("whether" in low or "matches" in low) and ("home" in low and ("city" in low or "district" in low or "geo" in low)):
        return "txn.geo_is_home"

    if "percent" in low and "monthly" in low:
        return "txn.amount_pct_of_monthly_avg"

    if "whether the payee is new" in low or "payee is new" in low or "never paid before" in low:
        return "counterparty.is_new"

    if ("how many days ago" in low or "days ago" in low) and ("first paid" in low or "first_seen" in low or "first seen" in low):
        return "counterparty.first_seen_days"

    if "confirmed" in low and ("fraudster" in low or "fraud" in low):
        return "counterparty.confirmed_fraud"

    # 9. Event fields (event.*)
    if "average monthly outgoing" in low or "monthly average outgoing" in low:
        return "event.customer.avg_monthly_out"
    if "account was opened" in low or "account age" in low:
        return "event.customer.account_age_days"
    if "last active" in low:
        return "event.customer.last_active_days"
    if "age band" in low or "customer's age" in low:
        return "event.customer.age_band"
    if "segment" in low:
        return "event.customer.segment"
    if "home city" in low or "home geo" in low or "usual city" in low or "usual district" in low:
        return "event.customer.home_geo"
    if "customer id" in low or "the customer's id" in low:
        return "event.customer.id"
    if "event type" in low or "type of event" in low or "kind of event" in low:
        return "event.type"
    if "amount" in low:
        return "event.amount"
    if "rail" in low:
        return "event.rail"
    if "entry mode" in low or "how the card was used" in low:
        return "event.entry_mode"
    if "biller" in low or "kind of bill" in low:
        return "event.biller_category"
    if "merchant" in low and "category" in low or "what the merchant sells" in low:
        return "event.merchant.category"
    if "merchant" in low and "country" in low:
        return "event.merchant.country"
    if "merchant" in low:
        return "event.merchant.id"
    if "card" in low:
        return "event.card_id"
    if "agent" in low:
        return "event.agent_id"
    if "beneficiary" in low and "bank" in low:
        return "event.beneficiary.bank"
    if "beneficiary" in low and "name" in low:
        return "event.beneficiary.name"
    if "beneficiary" in low:
        return "event.beneficiary.account_id"
    if ("payee" in low or "counterparty" in low) and "bank" in low:
        return "event.counterparty.bank"
    if ("payee" in low or "counterparty" in low) and "name" in low:
        return "event.counterparty.name"
    if ("payee" in low or "counterparty" in low) and ("first paid" in low or "first seen" in low):
        return "event.counterparty.first_seen"
    if "payee" in low or "counterparty" in low:
        return "event.counterparty.account_id"
    if "source country" in low or "remittance came from" in low:
        return "event.source_country"
    if "salary" in low and "source" in low or "who paid the salary" in low:
        return "event.source"
    if "whether the login worked" in low or "login succeeded" in low or "login success" in low:
        return "event.success"
    if "device" in low:
        return "event.device_id"
    if "city" in low or "district" in low or "place" in low or "geo" in low or "location" in low:
        return "event.geo"
    if "account" in low:
        return "event.account_id"
    if "verdict" in low:
        return "event.verdict"
    if "ref_seq" in low or "referenced" in low:
        return "event.ref_seq"

    # Unknown / undefined concept (per RL §1.6 item 5 -> reads a missing fact)
    slug = re.sub(r"[^a-z0-9]+", "_", low).strip("_")[:48] or "undefined"
    return f"unknown.{slug}"


def _try_shorthand_leaf(clause: str, mask: QuoteMask) -> LeafCondition | None:
    """Handle natural-language shorthand leaf conditions from RL §1.7 & Night 0."""
    s = clause.strip().rstrip(".")
    low = _strip_parens_text(s.lower())
    low = re.sub(r"\s+", " ", low).strip()

    # "the customer's [latest] SIM [card] was swapped/replaced 60 minutes ago or less"
    m_sim = re.search(
        r"(?:sim\s+(?:was\s+swapped|card\s+was\s+replaced)|latest\s+sim\s+swap(?:\s+was)?)"
        r"\s+(.+)$",
        low,
    )
    if m_sim:
        op, val = _parse_comparison_tail(m_sim.group(1), "f.mins_since_sim_swap", mask)
        return LeafCondition(fact="f.mins_since_sim_swap", op=op, value=val)

    # "the customer's password was reset 60 minutes ago or less"
    m_rst = re.search(r"password\s+was\s+reset\s+(.+)$", low)
    if m_rst and "method" not in low and "by" not in m_rst.group(1):
        op, val = _parse_comparison_tail(m_rst.group(1), "f.mins_since_reset", mask)
        return LeafCondition(fact="f.mins_since_reset", op=op, value=val)

    # "the customer's device was changed 60 minutes ago or less"
    m_dev = re.search(r"device\s+was\s+changed\s+(.+)$", low)
    if m_dev:
        op, val = _parse_comparison_tail(m_dev.group(1), "f.mins_since_device_change", mask)
        return LeafCondition(fact="f.mins_since_device_change", op=op, value=val)

    # "the customer added this payee as a beneficiary 30 minutes ago or less"
    m_ben = re.search(r"added\s+(?:this|the)\s+payee\s+as\s+a\s+beneficiary\s+(.+)$", low)
    if m_ben:
        op, val = _parse_comparison_tail(
            m_ben.group(1), "counterparty.mins_since_beneficiary_add", mask
        )
        return LeafCondition(fact="counterparty.mins_since_beneficiary_add", op=op, value=val)

    # "the customer's latest failed login was 10 minutes ago or less"
    m_fl = re.search(r"(?:latest\s+)?failed\s+login\s+was\s+(.+)$", low)
    if m_fl:
        op, val = _parse_comparison_tail(m_fl.group(1), "f.mins_since_fail", mask)
        return LeafCondition(fact="f.mins_since_fail", op=op, value=val)

    # "the customer's latest successful login was 10 minutes ago or less"
    m_sl = re.search(r"(?:latest\s+)?successful\s+login\s+was\s+(.+)$", low)
    if m_sl:
        op, val = _parse_comparison_tail(m_sl.group(1), "f.mins_since_login", mask)
        return LeafCondition(fact="f.mins_since_login", op=op, value=val)

    # "the customer has failed to log in 2 or more times in the 45 minutes before this event"
    m_fail = re.search(
        r"failed\s+to\s+log\s*in\s+(.+?)\s+times?\s+in\s+the\s+(\d+)\s*minutes?",
        low,
    )
    if m_fail:
        win = int(m_fail.group(2))
        fact = f"f.failed_logins_{win}m" if win in (20, 30, 45, 60) else (
            "f.failed_25m" if win == 25 else f"unknown.failed_logins_{win}m"
        )
        if "same device" in low or "this device" in low:
            fact = "f.dev_fail_30m" if win == 30 else f"unknown.dev_fail_{win}m"
        op, val = _parse_comparison_tail(m_fail.group(1), fact, mask)
        return LeafCondition(fact=fact, op=op, value=val)

    # "the account has already sent/made 1 or more outgoing payments (...) in the 10 minutes before this one"
    m_out = re.search(
        r"(?:already\s+(?:sent|made)|sent|made)\s+(.+?)\s+outgoing\s+payments?\s+in\s+the\s+(\d+)\s*minutes?",
        low,
    )
    if m_out:
        win = int(m_out.group(2))
        fact = "f.out_cnt_60m" if win == 60 else (
            f"f.out_count_{win}m" if win in (10, 15, 20, 25, 30) else f"unknown.out_count_{win}m"
        )
        op, val = _parse_comparison_tail(m_out.group(1), fact, mask)
        return LeafCondition(fact=fact, op=op, value=val)

    # "it's a transfer to a payee they/this customer have/has never paid before"
    if ("transfer" in low) and ("never paid before" in low or "new payee" in low):
        return LeafCondition(fact="counterparty.is_new", op=Operator.EQ, value=True)

    # "the payee has never been paid before" / "payee is new" (without "is missing")
    if ("never paid before" in low or "never been paid before" in low) and "sum" not in low:
        return LeafCondition(fact="counterparty.is_new", op=Operator.EQ, value=True)

    # "it's a transfer" / "the event is a transfer" / "it is a card payment"
    m_ev = re.fullmatch(
        r"(?:it(?:'s|\s+is)\s+(?:an?\s+)?|the\s+(?:event|transaction)\s+is\s+(?:an?\s+)?)(.+)",
        low,
    )
    if m_ev:
        rest = m_ev.group(1)
        for phrase, code in EVENT_TYPE_PHRASES:
            if rest == phrase:
                return LeafCondition(fact="event.type", op=Operator.EQ, value=code)

    # "sent by RTGS" / "sent over NPSB"
    m_rail = re.fullmatch(r"(?:sent\s+(?:by|via|over)\s+)(.+)", low)
    if m_rail:
        r_str = m_rail.group(1).strip()
        if r_str in RAIL_PHRASES:
            return LeafCondition(fact="event.rail", op=Operator.EQ, value=RAIL_PHRASES[r_str])

    # "the transaction is in the customer's home city" / "not in the customer's home city"
    if ("in the customer's home" in low or "from the customer's home" in low or "at the customer's home" in low) and (
        "city" in low or "district" in low or "geo" in low or "location" in low
    ):
        val = "not " not in low
        return LeafCondition(fact="txn.geo_is_home", op=Operator.EQ, value=val)

    # "confirmed ... fraudster"
    if ("confirmed" in low and ("fraudster" in low or "fraud" in low)) and "not " not in low and "missing" not in low:
        if not any(op_kw in low for op_kw in ("equals", "equal to", "other than", "one of", "none of")):
            return LeafCondition(fact="counterparty.confirmed_fraud", op=Operator.EQ, value=True)

    # "the login succeeded" / "the login worked" / "the login failed"
    if low in ("the login succeeded", "the login worked", "login succeeded", "login worked"):
        return LeafCondition(fact="event.success", op=Operator.EQ, value=True)
    if low in ("the login failed", "login failed"):
        return LeafCondition(fact="event.success", op=Operator.EQ, value=False)

    # "the customer is elderly" / "elderly customers"
    if re.fullmatch(r"(?:the\s+customer\s+is\s+(?:an?\s+)?)?elderly(?:\s+customers?)?", low):
        return LeafCondition(fact="event.customer.segment", op=Operator.EQ, value="ELDERLY")

    # "the customer is aged 60 or more"
    if re.search(r"aged\s+60\s+or\s+more", low):
        return LeafCondition(fact="event.customer.age_band", op=Operator.EQ, value="60+")

    # "the card was used online" / "at a point of sale"
    if "card was used" in low and ("online" in low or "point of sale" in low or "pos" in low):
        for phrase, code in ENTRY_MODE_PHRASES:
            if phrase in low:
                return LeafCondition(fact="event.entry_mode", op=Operator.EQ, value=code)

    return None


def _parse_comparison_tail(
    tail: str, fact_name: str, mask: QuoteMask
) -> tuple[Operator, Any]:
    """Parse an operator + value phrase such as '60 minutes ago or less' or 'at least 50000 Taka'."""
    s = tail.strip().rstrip(".")
    low = s.lower()

    # Check boundary operators (RL §1.7)
    m_or_more = re.match(r"^(.+?)\s+or\s+more$", s, flags=re.IGNORECASE)
    if m_or_more:
        return Operator.GTE, parse_value_token(m_or_more.group(1), fact_name, mask)

    m_at_least = re.match(r"^at\s+least\s+(.+)$", s, flags=re.IGNORECASE)
    if m_at_least:
        return Operator.GTE, parse_value_token(m_at_least.group(1), fact_name, mask)

    m_or_less = re.match(r"^(.+?)\s+(?:ago\s+)?or\s+less$", s, flags=re.IGNORECASE)
    if m_or_less:
        return Operator.LTE, parse_value_token(m_or_less.group(1), fact_name, mask)

    m_no_more = re.match(r"^no\s+more\s+than\s+(.+)$", s, flags=re.IGNORECASE)
    if m_no_more:
        return Operator.LTE, parse_value_token(m_no_more.group(1), fact_name, mask)

    m_more_than = re.match(r"^more\s+than\s+(.+)$", s, flags=re.IGNORECASE)
    if m_more_than:
        return Operator.GT, parse_value_token(m_more_than.group(1), fact_name, mask)

    m_less_than = re.match(r"^less\s+than\s+(.+)$", s, flags=re.IGNORECASE)
    if m_less_than:
        return Operator.LT, parse_value_token(m_less_than.group(1), fact_name, mask)

    if low in ("missing or null", "missing", "null"):
        return Operator.IS_MISSING, None

    return Operator.EQ, parse_value_token(s, fact_name, mask)


def parse_leaf(clause: str, mask: QuoteMask) -> LeafCondition:
    """Parse one atomic condition into LeafCondition(fact, op, value)."""
    shorthand = _try_shorthand_leaf(clause, mask)
    if shorthand is not None:
        return shorthand

    s = clause.strip().rstrip(".")

    # Ordered operator patterns (greedy subject finds rightmost operator; ties break by specificity)
    patterns: list[tuple[re.Pattern[str], Operator | None]] = [
        # is_missing
        (
            re.compile(r"^(.+)\s+is\s+missing(?:\s+or\s+null)?$", re.IGNORECASE),
            Operator.IS_MISSING,
        ),
        # contains_any
        (
            re.compile(
                r"^(.+)\s+contains\s+any\s+of\s+(?:these,?\s*ignoring\s+case\s*:?|the\s+following\s*:?)?\s*(.+)$",
                re.IGNORECASE,
            ),
            Operator.CONTAINS_ANY,
        ),
        # not_in
        (
            re.compile(
                r"^(.+)\s+is\s+none\s+of(?:\s+these\s*:|\s+the\s+following\s*:|\s*:)?\s*(.+)$",
                re.IGNORECASE,
            ),
            Operator.NOT_IN,
        ),
        # in
        (
            re.compile(
                r"^(.+)\s+is\s+(?:one\s+of(?:\s+these\s*:|\s+the\s+following\s*:|\s*:)?|in)\s*(.+)$",
                re.IGNORECASE,
            ),
            Operator.IN,
        ),
        # neq
        (
            re.compile(
                r"^(.+)\s+(?:is\s+not\s+equal\s+to|does\s+not\s+equal|is\s+something\s+other\s+than)\s+(.+)$",
                re.IGNORECASE,
            ),
            Operator.NEQ,
        ),
        # eq explicit
        (
            re.compile(
                r"^(.+)\s+(?:is\s+equal\s+to|equals)\s+(.+)$",
                re.IGNORECASE,
            ),
            Operator.EQ,
        ),
        # gte / lte / gt / lt with "is" / "was"
        (
            re.compile(
                r"^(.+)\s+(?:is|was)\s+(at\s+least\s+.+|no\s+more\s+than\s+.+|more\s+than\s+.+|less\s+than\s+.+|.+\s+or\s+(?:more|less))$",
                re.IGNORECASE,
            ),
            None,
        ),
        # generic "X is Y" / "X was Y"
        (
            re.compile(r"^(.+)\s+(?:is|was)\s+(.+)$", re.IGNORECASE),
            None,
        ),
    ]

    best_match: tuple[int, int, re.Match[str], Operator | None] | None = None
    for idx, (pat, fixed_op) in enumerate(patterns):
        m = pat.match(s)
        if not m:
            continue
        subj_len = len(m.group(1))
        if best_match is None or subj_len > best_match[0]:
            best_match = (subj_len, idx, m, fixed_op)

    if best_match is not None:
        _, _, m, fixed_op = best_match
        subj = m.group(1).strip()
        fact_name = _identify_fact(subj)
        if fixed_op == Operator.IS_MISSING:
            return LeafCondition(fact=fact_name, op=Operator.IS_MISSING, value=None)
        rhs = m.group(2).strip()
        if fixed_op in (Operator.IN, Operator.NOT_IN, Operator.CONTAINS_ANY):
            vals = parse_value_list(rhs, fact_name, mask)
            return LeafCondition(fact=fact_name, op=fixed_op, value=vals)
        if fixed_op in (Operator.EQ, Operator.NEQ):
            val = parse_value_token(rhs, fact_name, mask)
            return LeafCondition(fact=fact_name, op=fixed_op, value=val)
        op, val = _parse_comparison_tail(rhs, fact_name, mask)
        return LeafCondition(fact=fact_name, op=op, value=val)

    raise RuleCompileError(f"Unable to parse leaf condition: {mask.unmask_all_in_text(clause)}")


# --- Recursive-descent / structural splitter for logical grouping ---

def _mask_protected_spans(text: str) -> tuple[str, list[str]]:
    """Temporarily replace (...) and list tails after 'one of'/'none of'/'contains any' so 'and'/'or' inside them won't split."""
    saved: list[str] = []

    def _save(val: str) -> str:
        idx = len(saved)
        saved.append(val)
        return f"__P{idx}__"

    # 1. Parentheses
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "(":
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                j += 1
            out.append(_save(text[i:j]))
            i = j
        else:
            out.append(text[i])
            i += 1
    work = "".join(out)

    # 2. Protect empty-list idioms that contain commas
    work = re.sub(
        r"(?:an\s+empty\s+list\s+of\s+values,?\s*which\s+is\s+never\s+true|"
        r"(?:all|any)\s+of\s+an\s+empty\s+list\s+of\s+conditions(?:\s+are\s+met)?,?\s*which\s+is\s+always\s+(?:true|false))",
        lambda m: _save(m.group(0)),
        work,
        flags=re.IGNORECASE,
    )

    # 3. Protect list values following 'is one of ...', 'is none of ...', 'contains any of ...'
    list_pat = re.compile(
        r"((?:is\s+(?:one|none)\s+of(?:\s+(?:these|the\s+following))?\s*:?|"
        r"contains\s+any\s+of(?:\s+these,?\s*ignoring\s+case)?\s*:?)\s*"
        r"(?:__Q\d+__(?:\s*,\s*(?:(?:or|and)\s+)?__Q\d+__|\s+(?:or|and)\s+__Q\d+__)*|"
        r"__P\d+__|"
        r"[^.;]+?(?=(?:\s*,\s*(?:and|or)\s+(?:the|a|an|it|if|when|either|both|all|any|on\s+top)|$))))",
        re.IGNORECASE,
    )
    work = list_pat.sub(lambda m: _save(m.group(0)), work)

    # 4. Protect "or more", "or less", "missing or null"
    work = re.sub(
        r"\b(?:or\s+more|or\s+less|missing\s+or\s+null)\b",
        lambda m: _save(m.group(0)),
        work,
        flags=re.IGNORECASE,
    )
    return work, saved


def _restore_protected_spans(text: str, saved: list[str]) -> str:
    # Restore iteratively in case of nested placeholders
    prev = None
    cur = text
    while prev != cur:
        prev = cur
        cur = re.sub(r"__P(\d+)__", lambda m: saved[int(m.group(1))], cur)
    return cur


def _split_top_level(text: str, sep_kind: str) -> list[str]:
    """Split text on top-level 'and' or 'or' respecting 'both...and', 'either...or', 'all of these:', 'any of these:'."""
    work, saved = _mask_protected_spans(text)
    parts: list[str] = []
    buf_start = 0
    depth_both = 0
    depth_either = 0
    in_colon_group = False

    # Tokenize words/connectors with positions
    token_re = re.compile(
        r"(?:,\s*(?:and\s+on\s+top\s+of\s+(?:both|all)\s+of\s+those|on\s+top\s+of\s+(?:both|all)\s+of\s+those|and|or)\b"
        r"|\b(?:both|either|and|or)\b"
        r"|(?:all\s+of\s+these|any\s+(?:one\s+)?of\s+these|things\s+come\s+together|of\s+the\s+following)\s*:)",
        re.IGNORECASE,
    )

    for m in token_re.finditer(work):
        tok = m.group(0).lower().strip()
        if tok.endswith(":"):
            in_colon_group = True
            continue
        if tok == "both":
            depth_both += 1
            continue
        if tok == "either":
            depth_either += 1
            continue
        if tok == "and" and depth_both > 0:
            depth_both -= 1
            continue
        if tok == "or" and depth_either > 0:
            depth_either -= 1
            continue

        if depth_both == 0 and depth_either == 0 and not in_colon_group:
            is_and = "and" in tok or "on top of" in tok
            is_or = not is_and and "or" in tok
            if (sep_kind == "and" and is_and) or (sep_kind == "or" and is_or):
                chunk = work[buf_start : m.start()].strip(" ,")
                if chunk:
                    parts.append(_restore_protected_spans(chunk, saved))
                buf_start = m.end()

    tail = work[buf_start:].strip(" ,")
    if tail:
        parts.append(_restore_protected_spans(tail, saved))
    return parts


def _split_comma_list(text: str) -> list[str]:
    """Split a spoken list after 'all of these:' / 'any one of these:' / 'three things come together:'."""
    work, saved = _mask_protected_spans(text)
    # Split on ", and ", ", or ", ", ", " and ", " or " when outside both/either
    parts: list[str] = []
    buf_start = 0
    depth_both = 0
    depth_either = 0
    token_re = re.compile(
        r"(?:,\s*(?:and|or)\b|,|\b(?:both|either|and|or)\b)",
        re.IGNORECASE,
    )
    for m in token_re.finditer(work):
        tok = m.group(0).lower().strip()
        if tok == "both":
            depth_both += 1
            continue
        if tok == "either":
            depth_either += 1
            continue
        if tok == "and" and depth_both > 0:
            depth_both -= 1
            continue
        if tok == "or" and depth_either > 0:
            depth_either -= 1
            continue
        if depth_both == 0 and depth_either == 0:
            chunk = work[buf_start : m.start()].strip(" ,")
            if chunk:
                parts.append(_restore_protected_spans(chunk, saved))
            buf_start = m.end()

    tail = work[buf_start:].strip(" ,")
    if tail:
        parts.append(_restore_protected_spans(tail, saved))
    return parts


def parse_condition(cond_text: str, mask: QuoteMask) -> Condition:
    """Recursively parse an English condition phrase into a Condition AST."""
    s = cond_text.strip().rstrip(".")
    s = re.sub(r"^(?:that\s+)+", "", s, flags=re.IGNORECASE).strip()
    low = s.lower()

    # Empty condition groups (RL §1.7)
    if "empty list of conditions" in low:
        if low.startswith("all") or "always true" in low:
            return AllCondition(children=())
        return AnyCondition(children=())

    # 1. Try top-level 'and' / 'on top of' split first (unless entire expr is a single 'it is not the case that ...' or 'both ...' or 'either ...')
    and_parts = _split_top_level(s, "and")
    if len(and_parts) > 1:
        return AllCondition(children=tuple(parse_condition(p, mask) for p in and_parts))

    or_parts = _split_top_level(s, "or")
    if len(or_parts) > 1:
        return AnyCondition(children=tuple(parse_condition(p, mask) for p in or_parts))

    # 2. Negation: "it is not the case that <inner>"
    m_not = re.match(r"^it\s+is\s+not\s+the\s+case\s+that\s+(.+)$", s, flags=re.IGNORECASE | re.DOTALL)
    if m_not:
        return NotCondition(child=parse_condition(m_not.group(1), mask))

    # 3. "both A and B"
    if re.match(r"^both\s+", s, flags=re.IGNORECASE):
        inner = re.sub(r"^both\s+", "", s, flags=re.IGNORECASE).strip()
        parts = _split_top_level(inner, "and")
        if len(parts) > 1:
            return AllCondition(children=tuple(parse_condition(p, mask) for p in parts))

    # 4. "either A or B"
    if re.match(r"^either\s+", s, flags=re.IGNORECASE):
        inner = re.sub(r"^either\s+", "", s, flags=re.IGNORECASE).strip()
        parts = _split_top_level(inner, "or")
        if len(parts) > 1:
            return AnyCondition(children=tuple(parse_condition(p, mask) for p in parts))

    # 5. Spoken list for ALL: "all of these: ..." / "three things come together: ..."
    m_all_list = re.match(
        r"^(?:all\s+of\s+(?:these|the\s+following)|(?:\w+\s+)?things\s*(?:come\s+together|are\s+true|hold)?)\s*:\s*(.+)$",
        s,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m_all_list:
        items = _split_comma_list(m_all_list.group(1))
        return AllCondition(children=tuple(parse_condition(p, mask) for p in items))

    # 6. Spoken list for ANY: "any [one] of these: ..." / "at least one of these: ..."
    m_any_list = re.match(
        r"^(?:any(?:\s+one)?\s+of\s+(?:these|the\s+following)|at\s+least\s+one\s+of\s+(?:these|the\s+following))\s*:\s*(.+)$",
        s,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m_any_list:
        items = _split_comma_list(m_any_list.group(1))
        return AnyCondition(children=tuple(parse_condition(p, mask) for p in items))

    # 7. Atomic leaf condition
    return parse_leaf(s, mask)
