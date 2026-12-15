"""Check that stated totals add up, across a row and down a column."""

import re
from decimal import Decimal

from .checks import NOT_ADDITIVE, TOTAL_WORD, is_total_row
from .model import Flag, Row, Table
from .values import is_missing, parse_number

TRUST_SHARE = 0.6  # a sum rule must hold this often before its exceptions are reported
SUB_TOTAL = re.compile(r"\bsub[\s-]*total\b", re.IGNORECASE)


def _unit(value: Decimal) -> Decimal:
    """Rounding allowance: one step of the last decimal place; whole numbers must be exact."""
    exponent = value.as_tuple().exponent
    return Decimal(1).scaleb(exponent) if exponent < 0 else Decimal(0)


def _sum_cells(row: Row, columns: list[int]) -> Decimal | None:
    total = Decimal(0)
    for index in columns:
        if is_missing(row.cells[index]):
            continue
        value = parse_number(row.cells[index])
        if value is None:
            return None
        total += value
    return total


def _addends(table: Table, types: list[str], target: int) -> list[int]:
    return [
        i
        for i in range(target)
        if types[i] == "number"
        and not NOT_ADDITIVE.search(table.header[i])
        and not TOTAL_WORD.search(table.header[i])
    ]


def _compare(table: Table, target: int, parts: list[int]) -> list[tuple]:
    """(row, stated total, sum of parts, matches) for every row where both can be read."""
    results = []
    for row in table.rows:
        stated, added = parse_number(row.cells[target]), _sum_cells(row, parts)
        if stated is None or added is None or any(not row.cells[i] for i in parts):
            continue  # a missing part is reported by the empty check
        results.append((row, stated, added, abs(stated - added) <= _unit(stated)))
    return results


def _match_share(results: list[tuple]) -> float:
    return sum(ok for *_, ok in results) / len(results) if results else 0.0


def check_row_totals(table: Table, types: list[str]) -> list[Flag]:
    """A 'total' column is compared with the nearest run of number columns that adds up to it."""
    flags = []
    for target, name in enumerate(table.header):
        if not TOTAL_WORD.search(name) or types[target] != "number":
            continue
        columns = _addends(table, types, target)
        runs = [_compare(table, target, columns[start:]) for start in range(len(columns) - 1)]
        results = max(runs, key=_match_share, default=[])
        if _match_share(results) < TRUST_SHARE:
            continue  # this column is not a plain sum, so say nothing
        flags.extend(
            Flag(r.number, r.page, "row-total", f"'{name}' says {s:f}, the columns add to {a:f}")
            for r, s, a, ok in results
            if not ok
        )
    return flags


def _groups(table: Table) -> list[tuple[Row, list[list[Row]]]]:
    """Pair each total row with the row sets it may be adding up."""
    groups = []
    since_total: list[Row] = []
    everything: list[Row] = []
    for row in table.rows:
        if not is_total_row(row):
            since_total.append(row)
            everything.append(row)
            continue
        candidates = [list(since_total)]
        if not any(SUB_TOTAL.search(c) for c in row.cells[:2]):
            candidates.append(list(everything))
        groups.append((row, [c for c in candidates if c]))
        since_total = []
    return groups


def _column_sum(rows: list[Row], index: int) -> Decimal:
    return sum((parse_number(r.cells[index]) or Decimal(0) for r in rows), Decimal(0))


def check_column_totals(table: Table, types: list[str]) -> list[Flag]:
    """A 'Total' row is compared with the sum of the rows above it, column by column."""
    columns = [
        i
        for i, name in enumerate(table.header)
        if types[i] == "number" and not NOT_ADDITIVE.search(name)
    ]
    flags = []
    for total_row, candidates in _groups(table):
        matched, missed = 0, []
        for index in columns:
            stated = parse_number(total_row.cells[index])
            if stated is None or not candidates:
                continue
            sums = [_column_sum(rows, index) for rows in candidates]
            if any(abs(stated - added) <= _unit(stated) for added in sums):
                matched += 1
            else:
                missed.append((table.header[index], stated, sums[-1]))
        if missed and (matched >= len(missed) or matched + len(missed) == 1):
            flags.extend(
                Flag(
                    total_row.number,
                    total_row.page,
                    "column-total",
                    f"'{name}' says {stated:f}, the rows above add to {added:f}",
                )
                for name, stated, added in missed
            )
    return flags
