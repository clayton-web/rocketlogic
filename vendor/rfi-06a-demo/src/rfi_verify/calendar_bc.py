"""British Columbia business-day and business-hour helpers."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

VANCOUVER = ZoneInfo("America/Vancouver")


def parse_holidays(values: list[str]) -> set[date]:
    return {date.fromisoformat(item) for item in values}


def is_business_day(day: date, holidays: set[date]) -> bool:
    return day.weekday() < 5 and day not in holidays


def add_business_days(start: date, days: int, holidays: set[date]) -> date:
    """Return the date reached by advancing `days` BC business days after `start`."""
    if days < 0:
        raise ValueError("days must be non-negative")
    current = start
    remaining = days
    while remaining:
        current += timedelta(days=1)
        if is_business_day(current, holidays):
            remaining -= 1
    return current


def business_days_between(start: date, end: date, holidays: set[date]) -> int:
    """Count BC business days strictly after start through end, inclusive of end."""
    if end < start:
        return -business_days_between(end, start, holidays)
    count = 0
    current = start
    while current < end:
        current += timedelta(days=1)
        if is_business_day(current, holidays):
            count += 1
    return count


def settlement_date(posted: date, window_days: int, holidays: set[date]) -> date:
    return add_business_days(posted, window_days, holidays)


def is_settled(posted: date, cutoff: date, window_days: int, holidays: set[date]) -> bool:
    return cutoff >= settlement_date(posted, window_days, holidays)


def within_match_window(left: date, right: date, window_days: int, holidays: set[date]) -> bool:
    return abs(business_days_between(left, right, holidays)) <= window_days


def parse_vancouver_timestamp(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=VANCOUVER)
    return parsed.astimezone(VANCOUVER)


def elapsed_business_hours(start: datetime, end: datetime, holidays: set[date]) -> Decimal:
    """Elapsed hours that fall on BC business days between two Vancouver timestamps."""
    start_local = start.astimezone(VANCOUVER)
    end_local = end.astimezone(VANCOUVER)
    if end_local < start_local:
        return Decimal("-1")
    total_seconds = Decimal("0")
    cursor = start_local
    while cursor < end_local:
        next_midnight = datetime(
            cursor.year, cursor.month, cursor.day, tzinfo=VANCOUVER
        ) + timedelta(days=1)
        segment_end = min(end_local, next_midnight)
        if is_business_day(cursor.date(), holidays):
            total_seconds += Decimal(str((segment_end - cursor).total_seconds()))
        cursor = segment_end
    return (total_seconds / Decimal("3600")).quantize(Decimal("0.0001"))
