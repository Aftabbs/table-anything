from decimal import Decimal

import pytest

from table_anything.values import is_date, parse_number, strip_footnote, to_csv_value


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1,234", "1234"),
        ("12,34,567", "1234567"),
        ("(45.0)", "-45.0"),
        ("−7", "-7"),
        ("Rs. 90", "90"),
        ("₹-1,200", "-1200"),
        ("12%", "12"),
    ],
)
def test_reads_printed_numbers(text, expected):
    assert parse_number(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["30O", "1,23,4", "00123", "1.2.3", "twelve", ""])
def test_rejects_things_that_are_not_numbers(text):
    assert parse_number(text) is None


@pytest.mark.parametrize("text", ["1,234*", "1,234 †", "1,234[2]", "1,234 (a)", "1,234¹"])
def test_strips_footnote_markers(text):
    assert strip_footnote(text) == "1,234"


def test_keeps_a_cell_that_is_only_a_marker():
    assert strip_footnote("*") == "*"


@pytest.mark.parametrize("text", ["=HYPERLINK(1)", "@cmd", "+cmd|x"])
def test_neutralises_spreadsheet_formulas(text):
    assert to_csv_value(text) == "'" + text


def test_recognises_dates():
    assert is_date("01/11/2026") and is_date("3 Dec 2026") and not is_date("Part A")
