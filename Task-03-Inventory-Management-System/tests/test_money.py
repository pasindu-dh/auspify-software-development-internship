"""Unit tests for the Decimal money helpers."""

from decimal import Decimal

import pytest

from money import (
    CURRENCY_SYMBOL,
    format_money,
    format_money_input,
    line_value,
    parse_money_input,
    quantize_money,
    sum_money,
    to_decimal,
)


def test_quantize_money_uses_half_up_rounding():
    assert quantize_money("2.345") == Decimal("2.35")
    assert quantize_money("2.344") == Decimal("2.34")
    assert quantize_money(Decimal("10")) == Decimal("10.00")


def test_line_value_avoids_float_artifacts():
    assert line_value(3, "10.10") == Decimal("30.30")
    assert line_value(1, "0.10") == Decimal("0.10")
    assert line_value(7, "2.50") == Decimal("17.50")


def test_sum_money_is_exact():
    values = [Decimal("0.10"), Decimal("0.20"), Decimal("0.30")]
    assert sum_money(values) == Decimal("0.60")
    assert str(sum_money(values)) == "0.60"


def test_parse_money_input():
    assert parse_money_input("1,250.50") == Decimal("1250.50")
    assert parse_money_input(" 15 ") == Decimal("15")
    assert parse_money_input("") is None
    assert parse_money_input(None) is None
    assert parse_money_input("not money") is None
    assert parse_money_input("NaN") is None
    assert parse_money_input("-5.00") == Decimal("-5.00")


def test_format_helpers():
    assert CURRENCY_SYMBOL == "Rs."
    assert format_money(Decimal("1234.5")) == "Rs. 1,234.50"
    assert format_money(Decimal("0"), symbol=False) == "0.00"
    assert format_money_input(Decimal("12.5")) == "12.50"


def test_to_decimal_rejects_invalid_values():
    assert to_decimal("12.30") == Decimal("12.30")
    assert to_decimal(Decimal("1.25")) == Decimal("1.25")
    with pytest.raises(ValueError):
        to_decimal("abc")
    with pytest.raises(ValueError):
        to_decimal(True)
