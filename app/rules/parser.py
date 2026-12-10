"""Natural-language text segmentation and fact/operator/value extraction."""

from dataclasses import dataclass
import re
from typing import Any

from app.models.rules import Decision, Operator, ReasonCode, RuleOutcome
from app.rules.rule_conventions import (
    AGE_BAND_PHRASES,
    DECISION_WORDS,
    ENTRY_MODE_PHRASES,
    EVENT_TYPE_PHRASES,
    FREEZE_RE,
    RAIL_PHRASES,
    REASON_PHRASES,
    SEGMENT_PHRASES,
    STOP_FALSE_RE,
    STOP_TRUE_RE,
    VERDICT_PHRASES,
)


class RuleCompileError(Exception):
    """Raised when a rule text cannot be deterministically parsed."""


@dataclass
class QuoteMask:
    masked_text: str
    quotes: list[str]

    def unmask_value(self, token: str) -> str | None:
        m = re.fullmatch(r"__Q(\d+)__", token.strip())
        if not m:
            return None
        return self.quotes[int(m.group(1))]

    def unmask_all_in_text(self, text: str) -> str:
        def repl(m: re.Match[str]) -> str:
            return '"' + self.quotes[int(m.group(1))] + '"'

        return re.sub(r"__Q(\d+)__", repl, text)


def mask_quotes(text: str) -> QuoteMask:
    """Replace double-quoted strings with __Q0__, __Q1__, ... placeholders."""
    quotes: list[str] = []
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            buf: list[str] = []
            closed = False
            while j < n:
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if text[j] == '"':
                    closed = True
                    break
                buf.append(text[j])
                j += 1
            if not closed:
                raise RuleCompileError("Unclosed double quote in rule text")
            idx = len(quotes)
            quotes.append("".join(buf))
            out.append(f"__Q{idx}__")
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return QuoteMask(masked_text="".join(out), quotes=quotes)


def parse_outcome_and_stop(masked_text: str) -> tuple[str, RuleOutcome, bool]:
    """Split a rule text into (condition_text, RuleOutcome, stop_flag)."""
    work = masked_text.strip()

    # 1. Extract stop flag (always said)
    has_stop_true = bool(STOP_TRUE_RE.search(work))
    has_stop_false = bool(STOP_FALSE_RE.search(work))
    if has_stop_true == has_stop_false:
        raise RuleCompileError("Could not uniquely identify stop flag in rule text")
    stop = has_stop_true

    # Remove stop clause/sentence
    work = re.sub(
        r"(?:[.,]?\s*(?:and\s+)?(?:once\s+(?:that|it)\s+matches,?\s*|when\s+it\s+matches,?\s*)?)"
        r"(?:(?:don't|do\s+not)\s+check\s+any\s+further\s+rules|keep\s+checking\s+the\s+rest)\.?",
        "",
        work,
        flags=re.IGNORECASE,
    ).strip()

    # 2. Separate outcome clause from condition clause.
    # Two primary shapes:
    # A) Condition first: "If/When <cond>, [then] <outcome>"
    # B) Outcome first: "<outcome> when/if <cond>"
    outcome_text: str | None = None
    cond_text: str | None = None

    # Check if starts with outcome verb ("Approve ...", "Hold ...", "Decline ...")
    start_outcome_match = re.match(
        r"^(approve|hold|decline)\b(.*?)\b(?:when|if)\b\s*(.+)$",
        work,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if start_outcome_match:
        # Careful: ensure "when/if" is after the reason/freeze part and not inside something else
        verb_and_rest = start_outcome_match.group(1) + start_outcome_match.group(2)
        if any(phrase in verb_and_rest.lower() for phrase, _ in REASON_PHRASES):
            outcome_text = verb_and_rest.strip(" ,.")
            cond_text = start_outcome_match.group(3).strip(" .")

    if outcome_text is None:
        # Look for ", then <outcome>" or ", <outcome>" near the end
        # Find the last occurrence of ", then " or ", (approve|hold|decline)"
        then_match = re.search(
            r",\s*(?:then\s+)?((?:approve|hold|decline)\b.+)$",
            work,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not then_match:
            # Also allow sentence boundary before outcome: "<cond>. Approve/Hold/Decline ..."
            then_match = re.search(
                r"(?:\.\s+|^)((?:approve|hold|decline)\b.+)$",
                work,
                flags=re.IGNORECASE | re.DOTALL,
            )
        if then_match:
            outcome_text = then_match.group(1).strip(" ,.")
            cond_text = work[: then_match.start()].strip(" ,.")
            cond_text = re.sub(r"^(?:if|when)\s+", "", cond_text, flags=re.IGNORECASE).strip()

    if not outcome_text or cond_text is None or not cond_text.strip():
        raise RuleCompileError(f"Could not separate condition and outcome in: {masked_text}")

    # Parse decision, reason, freeze from outcome_text
    dec_match = re.search(r"\b(approve|hold|decline)\b", outcome_text, re.IGNORECASE)
    if not dec_match:
        raise RuleCompileError(f"Missing decision in outcome: {outcome_text}")
    decision = DECISION_WORDS[dec_match.group(1).lower()]

    out_lower = outcome_text.lower()
    reason: ReasonCode | None = None
    for phrase, code in REASON_PHRASES:
        if phrase in out_lower:
            reason = code
            break
    if reason is None:
        raise RuleCompileError(f"Missing reason code in outcome: {outcome_text}")

    freeze = bool(FREEZE_RE.search(outcome_text))
    if freeze and decision != Decision.DECLINE:
        raise RuleCompileError("Freeze is only permitted on DECLINE rules")

    return cond_text, RuleOutcome(decision=decision, reason=reason, freeze=freeze), stop


def _extract_number(text: str) -> int | None:
    m = re.search(r"(?<![A-Za-z0-9_])(-?\d+)(?![A-Za-z0-9_])", text)
    if not m:
        return None
    return int(m.group(1))


def parse_value_token(
    raw_val: str,
    fact_name: str,
    mask: QuoteMask,
) -> Any:
    """Parse a single scalar value from English text, respecting typed overrides."""
    s = raw_val.strip().rstrip(".")
    s = re.sub(r"^(?:the\s+value\s+)", "", s, flags=re.IGNORECASE).strip()

    # Explicit typed overrides from RL §1.7: "the number 1", "the string __Q0__"
    num_type = re.fullmatch(r"(?:the\s+)?number\s+(-?\d+)", s, flags=re.IGNORECASE)
    if num_type:
        return int(num_type.group(1))
    str_type = re.fullmatch(r"(?:the\s+)?string\s+(__Q\d+__)", s, flags=re.IGNORECASE)
    if str_type:
        q = mask.unmask_value(str_type.group(1))
        if q is not None:
            return q
    bool_type = re.fullmatch(r"(?:the\s+)?boolean\s+(true|false)", s, flags=re.IGNORECASE)
    if bool_type:
        return bool_type.group(1).lower() == "true"

    # Quoted string
    q = mask.unmask_value(s)
    if q is not None:
        return q

    s_low = s.lower()
    if s_low == "true":
        return True
    if s_low == "false":
        return False
    if s_low == "null":
        return None

    # Number with optional unit ("50000 Taka", "60 minutes ago", "2 times", "15 days")
    num_unit = re.fullmatch(
        r"(-?\d+)\s*(?:taka|bdt|minutes?|mins?|days?|times?|percent|%|years?)?(?:\s+ago)?",
        s,
        flags=re.IGNORECASE,
    )
    if num_unit:
        return int(num_unit.group(1))

    # Enum matching based on fact_name (or general published enum words)
    if fact_name == "event.type":
        for phrase, code in EVENT_TYPE_PHRASES:
            if phrase in s_low:
                return code

    if fact_name == "event.rail":
        for phrase, code in RAIL_PHRASES.items():
            if re.search(rf"\b{re.escape(phrase)}\b", s_low):
                return code

    if fact_name == "event.customer.segment":
        for phrase, code in SEGMENT_PHRASES:
            if re.search(rf"\b{re.escape(phrase)}\b", s_low):
                return code

    if fact_name == "event.customer.age_band":
        for phrase, code in AGE_BAND_PHRASES:
            if phrase in s_low:
                return code

    if fact_name == "event.entry_mode":
        for phrase, code in ENTRY_MODE_PHRASES:
            if re.search(rf"\b{re.escape(phrase)}\b", s_low):
                return code

    if fact_name == "event.verdict":
        for phrase, code in VERDICT_PHRASES.items():
            if re.search(rf"\b{re.escape(phrase)}\b", s_low):
                return code

    # Fallback: check if single quoted token embedded
    m_q = re.search(r"(__Q\d+__)", s)
    if m_q:
        val = mask.unmask_value(m_q.group(1))
        if val is not None:
            return val

    # Last-resort integer
    n = _extract_number(s)
    if n is not None:
        return n

    return mask.unmask_all_in_text(s)


def parse_value_list(raw_list: str, fact_name: str, mask: QuoteMask) -> list[Any]:
    """Parse a list of values preserving order, supporting empty lists."""
    s = raw_list.strip().rstrip(".")
    low = s.lower()
    if "empty list" in low:
        return []

    # Strip leading colons or phrases like "these:"
    s = re.sub(r"^(?:these|the\s+following)\s*:\s*", "", s, flags=re.IGNORECASE).strip()

    # Split by commas and trailing ", or" / " or " / ", and" / " and "
    # Note: quoted strings are masked as __Q0__, so commas/or inside quotes are safe!
    parts = re.split(r"\s*,\s*(?:or\s+|and\s+)?|\s+(?:or|and)\s+", s)
    result: list[Any] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        result.append(parse_value_token(p, fact_name, mask))
    return result
