"""Timestamp and date parsing utilities for Bangladesh Standard Time (UTC+06:00)."""

from datetime import date, datetime, timedelta, timezone
import re

DHAKA_TZ = timezone(timedelta(hours=6))

# Strict whole-second ISO timestamp with +06:00 offset: YYYY-MM-DDTHH:MM:SS+06:00
_TS_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})\+06:00$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def parse_dhaka_timestamp(value: str) -> datetime:
    """Parse a strict YYYY-MM-DDTHH:MM:SS+06:00 timestamp into an aware datetime.

    Raises ValueError if the format or calendar values are invalid.
    """
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string")
    match = _TS_RE.match(value)
    if not match:
        raise ValueError(f"Invalid timestamp format: {value!r}")
    year, month, day, hour, minute, second = (int(g) for g in match.groups())
    return datetime(year, month, day, hour, minute, second, tzinfo=DHAKA_TZ)


def parse_date_yyyy_mm_dd(value: str) -> date:
    """Parse a strict YYYY-MM-DD calendar date.

    Raises ValueError if the format or calendar values are invalid.
    """
    if not isinstance(value, str):
        raise ValueError("Date must be a string")
    match = _DATE_RE.match(value)
    if not match:
        raise ValueError(f"Invalid date format: {value!r}")
    year, month, day = (int(g) for g in match.groups())
    return date(year, month, day)


def dhaka_hour_bucket(ts: datetime) -> tuple[date, int]:
    """Return the (Dhaka calendar date, Dhaka hour 0-23) bucket for a timestamp."""
    dhaka_dt = ts.astimezone(DHAKA_TZ)
    return (dhaka_dt.date(), dhaka_dt.hour)


def whole_minutes_between(earlier: datetime, later: datetime) -> int:
    """Return whole minutes elapsed from earlier to later, rounded down."""
    delta_seconds = int((later - earlier).total_seconds())
    return delta_seconds // 60
