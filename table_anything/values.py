"""Parse the text of one cell into a number, a date or plain text."""

import re
from decimal import Decimal

MISSING = {"", "-", "--", "–", "—", "..", "...", "n/a", "na", "n.a.", "nil"}
CURRENCY = re.compile(r"^(?:rs\.?|inr|usd|eur|gbp|[₹$€£])\s*|\s*(?:[₹$€£]|%)$", re.IGNORECASE)
FOOTNOTE = re.compile(r"(?:\s*(?:[*†‡§¶#^]+|[¹²³⁴⁵⁶⁷⁸⁹⁰]+|\[\w{1,2}\]|\([a-z]\)))+$")
PLAIN = re.compile(r"^\d+(?:\.\d+)?$|^\.\d+$")
WESTERN = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
INDIAN = re.compile(r"^\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$")
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
DATE = re.compile(
    rf"^(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}"
    rf"|\d{{1,2}}[\s-]{MONTH}[\s,-]*\d{{2,4}}|{MONTH}\s+\d{{1,2}},?\s+\d{{4}})$",
    re.IGNORECASE,
)


def strip_footnote(text: str) -> str:
    """Remove trailing footnote markers, but never empty a cell that is only a marker."""
    stripped = FOOTNOTE.sub("", text).strip()
    return stripped or text


def is_missing(text: str) -> bool:
    return text.strip().lower() in MISSING


def parse_number(text: str) -> Decimal | None:
    """Read 1,234 / 12,34,567 / (45.0) / -7 / Rs. 90 / 12% ; return None for anything else."""
    value = text.strip().replace("−", "-")
    negative = value.startswith("(") and value.endswith(")")
    if negative:
        value = value[1:-1].strip()
    value = CURRENCY.sub("", value).strip()
    if value.startswith(("-", "+")):
        negative = negative or value[0] == "-"
        value = CURRENCY.sub("", value[1:]).strip()
    if not (PLAIN.match(value) or WESTERN.match(value) or INDIAN.match(value)):
        return None
    if len(value) > 1 and value[0] == "0" and value[1] != ".":
        return None  # leading zero: an identifier such as 00123, keep it as text
    number = Decimal(value.replace(",", ""))
    return -number if negative else number


def is_date(text: str) -> bool:
    return bool(DATE.match(text.strip()))


def to_csv_value(text: str) -> str:
    """Normalise numbers; neutralise text that a spreadsheet would run as a formula."""
    number = parse_number(text)
    if number is not None:
        return f"{number:f}"
    if text.startswith(("=", "@", "\t")) or (text.startswith(("+", "-")) and not is_missing(text)):
        return "'" + text
    return text
