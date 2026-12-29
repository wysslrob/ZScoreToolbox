"""Tests for number parsing in the data engine (German CSV formats)."""

import pytest

from src.zscore_toolbox.data_engine import _parse_number


def test_german_format_thousand_and_decimal():
    assert _parse_number("1.234,56", 1, "x") == 1234.56


def test_english_format_thousand_and_decimal():
    assert _parse_number("1,234,567.5", 1, "x") == 1234567.5


def test_plain_decimal_untouched():
    assert _parse_number("1234.56", 1, "x") == 1234.56


def test_comma_only_remains_decimal():
    # Today's behaviour for '1,234' (single comma -> decimal) must stay.
    assert _parse_number("1,234", 1, "x") == 1.234
    assert _parse_number("1,5", 1, "x") == 1.5


def test_last_separator_wins():
    # When both . and , appear, the later one is the decimal separator.
    assert _parse_number("1.234.567,89", 1, "x") == 1234567.89
    assert _parse_number("1,234.56", 1, "x") == 1234.56


def test_invalid_raises():
    with pytest.raises(Exception):
        _parse_number("abc", 1, "x")