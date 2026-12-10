"""Published Rule Language Section 1.7 conventions, enum mappings, and outcome words."""

import re

from app.models.rules import Decision, ReasonCode

DECISION_WORDS: dict[str, Decision] = {
    "approve": Decision.APPROVE,
    "hold": Decision.HOLD,
    "decline": Decision.DECLINE,
}

REASON_PHRASES: list[tuple[str, ReasonCode]] = [
    ("account takeover", ReasonCode.ACCOUNT_TAKEOVER),
    ("mule activity", ReasonCode.MULE_ACTIVITY),
    ("social engineering scam", ReasonCode.SOCIAL_ENGINEERING_SCAM),
    ("card testing", ReasonCode.CARD_TESTING),
    ("dormant reactivation", ReasonCode.DORMANT_REACTIVATION),
    ("no fraud reason", ReasonCode.NONE),
]

EVENT_TYPE_PHRASES: list[tuple[str, str]] = [
    ("incoming remittances", "REMITTANCE_IN"),
    ("incoming remittance", "REMITTANCE_IN"),
    ("remittance", "REMITTANCE_IN"),
    ("salary credits", "SALARY_CREDIT"),
    ("salary credit", "SALARY_CREDIT"),
    ("mfs cash-outs", "MFS_CASHOUT"),
    ("mfs cash-out", "MFS_CASHOUT"),
    ("mfs cashouts", "MFS_CASHOUT"),
    ("mfs cashout", "MFS_CASHOUT"),
    ("cash-outs", "MFS_CASHOUT"),
    ("cash-out", "MFS_CASHOUT"),
    ("card payments", "CARD_TXN"),
    ("card payment", "CARD_TXN"),
    ("card transactions", "CARD_TXN"),
    ("card transaction", "CARD_TXN"),
    ("bill payments", "BILL_PAY"),
    ("bill payment", "BILL_PAY"),
    ("beneficiary adds", "BENEFICIARY_ADD"),
    ("beneficiary add", "BENEFICIARY_ADD"),
    ("device changes", "DEVICE_CHANGE"),
    ("device change", "DEVICE_CHANGE"),
    ("password resets", "PASSWORD_RESET"),
    ("password reset", "PASSWORD_RESET"),
    ("sim swaps", "SIM_SWAP"),
    ("sim swap", "SIM_SWAP"),
    ("analyst verdicts", "ANALYST_VERDICT"),
    ("analyst verdict", "ANALYST_VERDICT"),
    ("transfers", "TRANSFER"),
    ("transfer", "TRANSFER"),
    ("logins", "LOGIN"),
    ("login", "LOGIN"),
]

RAIL_PHRASES: dict[str, str] = {
    "npsb": "NPSB",
    "beftn": "BEFTN",
    "rtgs": "RTGS",
    "internal": "INTERNAL",
}

SEGMENT_PHRASES: list[tuple[str, str]] = [
    ("expat family", "EXPAT_FAMILY"),
    ("expat_family", "EXPAT_FAMILY"),
    ("students", "STUDENT"),
    ("student", "STUDENT"),
    ("salaried", "SALARIED"),
    ("business", "BUSINESS"),
    ("elderly", "ELDERLY"),
    ("general", "GENERAL"),
]

AGE_BAND_PHRASES: list[tuple[str, str]] = [
    ("18-25", "18-25"),
    ("18 to 25", "18-25"),
    ("26-35", "26-35"),
    ("26 to 35", "26-35"),
    ("36-45", "36-45"),
    ("36 to 45", "36-45"),
    ("46-59", "46-59"),
    ("46 to 59", "46-59"),
    ("aged 60 or more", "60+"),
    ("60 or more", "60+"),
    ("60+", "60+"),
]

ENTRY_MODE_PHRASES: list[tuple[str, str]] = [
    ("point of sale", "POS"),
    ("pos", "POS"),
    ("online", "ONLINE"),
]

VERDICT_PHRASES: dict[str, str] = {
    "fraud": "FRAUD",
    "legit": "LEGIT",
}

STOP_TRUE_RE = re.compile(
    r"\b(?:don't|do\s+not)\s+check\s+any\s+further\s+rules\b",
    re.IGNORECASE,
)
STOP_FALSE_RE = re.compile(
    r"\bkeep\s+checking\s+the\s+rest\b",
    re.IGNORECASE,
)
FREEZE_RE = re.compile(r"\bfreeze\s+the\s+account\b", re.IGNORECASE)
