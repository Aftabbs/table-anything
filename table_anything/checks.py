"""Row checks. Each one returns flags; none of them changes the data."""

import re
from math import log10
from statistics import median

from .model import Flag, Row, Table
from .values import is_date, is_missing, parse_number

TYPE_SHARE = 0.8  # share of filled cells that fixes a column's type
FILLED_SHARE = 0.9  # a column this full is treated as required
MIN_FOR_OUTLIER = 8
OUTLIER_SHARE = 0.05  # more "outliers" than this means the column is simply mixed
MISREAD_SHARE = 0.5  # a structural check failing on most rows points at the extraction
STRUCTURAL = ("cell-count", "type", "empty")
TOTAL_WORD = re.compile(r"\b(?:grand\s+|sub[\s-]*)?total\b", re.IGNORECASE)
NOT_ADDITIVE = re.compile(
    r"%|\b(?:no|sl|s\.no|sr|id|code|year|rank|rate|ratio|percent|average|avg|age|pin)\b",
    re.IGNORECASE,
)


def is_total_row(row: Row) -> bool:
    return any(TOTAL_WORD.search(c) and parse_number(c) is None for c in row.cells[:2])


def column_types(table: Table) -> list[str]:
    types = []
    for index in range(len(table.header)):
        filled = [r.cells[index] for r in table.rows if not is_missing(r.cells[index])]
        numbers = sum(parse_number(v) is not None for v in filled)
        dates = sum(is_date(v) for v in filled)
        if filled and numbers / len(filled) >= TYPE_SHARE:
            types.append("number")
        elif filled and dates / len(filled) >= TYPE_SHARE:
            types.append("date")
        else:
            types.append("text")
    return types


def _flag(row: Row, check: str, reason: str) -> Flag:
    return Flag(row=row.number, page=row.page, check=check, reason=reason)


def check_cell_count(table: Table) -> list[Flag]:
    width = len(table.header)
    return [
        _flag(r, "cell-count", f"row has {width - r.short_by} cells, header has {width}")
        for r in table.rows
        if r.short_by and not is_total_row(r)
    ]


def check_types(table: Table, types: list[str]) -> list[Flag]:
    flags = []
    readers = {"number": lambda v: parse_number(v) is not None, "date": is_date}
    for index, kind in enumerate(types):
        if kind not in readers:
            continue
        for row in table.rows:
            value = row.cells[index]
            if not is_missing(value) and not readers[kind](value) and not is_total_row(row):
                reason = f"expected a {kind} in '{table.header[index]}', got '{value}'"
                flags.append(_flag(row, "type", reason))
    return flags


def check_required(table: Table) -> list[Flag]:
    flags = []
    body = [r for r in table.rows if not is_total_row(r)]
    for index, name in enumerate(table.header):
        empty = [r for r in body if not r.cells[index].strip()]
        if not body or 1 - len(empty) / len(body) < FILLED_SHARE:
            continue
        reason = f"'{name}' is empty, though the column is almost always filled"
        flags.extend(_flag(r, "empty", reason) for r in empty if not r.short_by)
    return flags


def check_duplicates(table: Table) -> list[Flag]:
    seen: dict[tuple, int] = {}
    flags = []
    for row in table.rows:
        if is_total_row(row):
            continue
        key = tuple(row.cells)
        if key in seen:
            flags.append(_flag(row, "duplicate", f"same values as row {seen[key]}"))
        else:
            seen[key] = row.number
    return flags


def check_outliers(table: Table, types: list[str]) -> list[Flag]:
    """Flag values at least 10x away from the column median and far beyond its usual spread."""
    flags = []
    body = [r for r in table.rows if not is_total_row(r)]
    for index, name in enumerate(table.header):
        if types[index] != "number" or NOT_ADDITIVE.search(name):
            continue
        values = [(r, parse_number(r.cells[index])) for r in body]
        logs = [(r, v, log10(abs(float(v)))) for r, v in values if v]
        if len(logs) < MIN_FOR_OUTLIER:
            continue
        middle = median(x for _, _, x in logs)
        spread = median(abs(x - middle) for _, _, x in logs)
        typical = median(float(v) for _, v, _ in logs)
        far = [(r, v) for r, v, x in logs if abs(x - middle) > max(1.0, 5 * spread)]
        if len(far) > max(3, OUTLIER_SHARE * len(logs)):
            continue
        for row, value in far:
            reason = f"value {value:f} in '{name}' is far from the median of {typical:g}"
            flags.append(_flag(row, "outlier", reason))
    return flags


def run_checks(table: Table) -> list[Flag]:
    from .totals import check_column_totals, check_row_totals

    types = column_types(table)
    flags = [
        *check_cell_count(table),
        *check_types(table, types),
        *check_required(table),
        *check_duplicates(table),
        *check_outliers(table, types),
        *check_row_totals(table, types),
        *check_column_totals(table, types),
    ]
    return sorted(flags, key=lambda f: (f.row, f.check))


def split_misreads(table: Table, flags: list[Flag]) -> tuple[list[Flag], list[str]]:
    """Fold a check that fails on most rows into one warning about the whole table."""
    warnings = []
    for check in STRUCTURAL:
        hit = {f.row for f in flags if f.check == check}
        if len(table.rows) >= 4 and len(hit) > MISREAD_SHARE * len(table.rows):
            warnings.append(
                f"the {check} check failed on {len(hit)} of {len(table.rows)} rows, "
                "so this table was probably not read correctly. Compare it with the source."
            )
            flags = [f for f in flags if f.check != check]
    return flags, warnings
