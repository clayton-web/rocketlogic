"""Exact CAD money helpers. Binary floats are never accepted."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

TWOPLACES = Decimal("0.01")
ZERO = Decimal("0.00")
_MONEY_RE = re.compile(r"^-?\d+(\.\d{1,2})?$")
_RATE_RE = re.compile(r"^-?\d+(\.\d+)?$")


class MoneyError(ValueError):
    """Raised when a monetary value is not an exact decimal string."""


def reject_float(value: Any, field_name: str = "value") -> None:
    if isinstance(value, float):
        raise MoneyError(f"{field_name} rejects binary float values")


def parse_money(value: Any, field_name: str = "amount") -> Decimal:
    """Parse an exact decimal money string and quantize to cents."""
    reject_float(value, field_name)
    if isinstance(value, Decimal):
        quantized = value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)
        if quantized != value:
            raise MoneyError(f"{field_name} must already be quantized to cents")
        return quantized
    if isinstance(value, int) and not isinstance(value, bool):
        raise MoneyError(f"{field_name} must be an exact decimal string, not an integer")
    if not isinstance(value, str):
        raise MoneyError(f"{field_name} must be an exact decimal string")
    text = value.strip()
    if not _MONEY_RE.fullmatch(text):
        raise MoneyError(f"{field_name} is not an exact decimal string: {value!r}")
    return Decimal(text).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def parse_rate(value: Any, field_name: str = "rate") -> Decimal:
    """Parse a non-money decimal rate string (for example a fee rate or GST rate)."""
    reject_float(value, field_name)
    if isinstance(value, Decimal):
        return value
    if not isinstance(value, str):
        raise MoneyError(f"{field_name} must be an exact decimal string")
    text = value.strip()
    if not _RATE_RE.fullmatch(text):
        raise MoneyError(f"{field_name} is not an exact decimal string: {value!r}")
    return Decimal(text)


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def money_str(value: Decimal) -> str:
    return f"{q2(value):.2f}"
