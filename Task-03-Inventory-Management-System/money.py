"""Decimal-based money helpers.

SQLite stores prices as REAL to match the project specification, but all
financial arithmetic is performed with ``Decimal`` and rounded to two decimal
places using ROUND_HALF_UP.  Totals are therefore never accumulated as binary
floating-point values.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CURRENCY_SYMBOL = "Rs."
TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(value: object) -> Decimal:
    """Convert a stored/displayed value to Decimal without float arithmetic."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise ValueError("Boolean values are not valid monetary amounts.")
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid monetary value: {value!r}") from exc


def quantize_money(value: object) -> Decimal:
    """Round a monetary value to exactly two decimal places (half up)."""
    return to_decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def money_to_storage(value: object) -> float:
    """Prepare a Decimal for storage in SQLite's REAL column."""
    return float(quantize_money(value))


def line_value(quantity: int, unit_price: object) -> Decimal:
    """Calculate quantity x unit price using Decimal arithmetic."""
    return quantize_money(Decimal(int(quantity)) * quantize_money(unit_price))


def sum_money(values) -> Decimal:
    """Sum Decimal money values exactly and round the result once."""
    total = ZERO
    for value in values:
        total += quantize_money(value)
    return quantize_money(total)


def format_money(value: object, *, symbol: bool = True) -> str:
    """Format money for display, e.g. ``Rs. 1,250.00``."""
    amount = quantize_money(value)
    text = f"{amount:,.2f}"
    return f"{CURRENCY_SYMBOL} {text}" if symbol else text


def format_money_input(value: object) -> str:
    """Format money for an HTML input value, e.g. ``1250.00``."""
    return f"{quantize_money(value):.2f}"


def parse_money_input(raw: str | None) -> Decimal | None:
    """Parse a user-entered amount, allowing thousands separators.

    Returns ``None`` for blank or malformed input.  The caller decides how to
    report the validation error.
    """
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "")
    if not text:
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return value
