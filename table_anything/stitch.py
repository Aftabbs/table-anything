"""Build headers and join tables that continue across pages."""

import re

from .extract import RawRow, RawTable
from .model import Row, Table
from .values import parse_number

MAX_HEADER_ROWS = 3
YEAR = re.compile(r"^(?:19|20)\d\d$")


def _has_data(row: RawRow) -> bool:
    return any(
        cell and parse_number(cell) is not None and not YEAR.match(cell) for cell in row.cells
    )


def header_depth(rows: list[RawRow]) -> int:
    """Count header rows: no numbers, and extra rows only under a merged or blank header cell."""
    if len(rows) < 2 or _has_data(rows[0]):
        return 0
    depth = 1
    while depth < min(MAX_HEADER_ROWS, len(rows) - 1):
        spans = any(not cell for cell in rows[depth - 1].cells)
        if not spans or _has_data(rows[depth]):
            break
        depth += 1
    return depth


def flatten_header(rows: list[RawRow], width: int) -> list[str]:
    """Join stacked header rows, carrying a spanning title across the columns it covers."""
    levels = []
    for position, row in enumerate(rows):
        cells = list(row.cells)
        if position < len(rows) - 1:
            for index in range(1, width):
                if cells[index] is None:
                    cells[index] = cells[index - 1]
        levels.append(cells)
    names: list[str] = []
    for index in range(width):
        parts: list[str] = []
        for level in levels:
            text = (level[index] or "").strip()
            if text and text not in parts:
                parts.append(text)
        name = " ".join(parts) or f"column_{index + 1}"
        while name in names:
            name += "_2"
        names.append(name)
    return names


def _to_row(raw: RawRow, page: int) -> Row:
    short_by = sum(cell is None for cell in raw.cells)
    cells = [cell or "" for cell in raw.cells]
    return Row(cells=cells, page=page, bbox=raw.bbox, short_by=short_by)


def _continues(table: Table, last: RawTable, current: RawTable, header: list[str] | None) -> bool:
    if current.page != last.page + 1 or not (last.last_on_page and current.first_on_page):
        return False
    if current.width != len(table.header):
        return False
    return header is None or header == table.header


def stitch(raw_tables: list[RawTable]) -> list[Table]:
    tables: list[Table] = []
    last: RawTable | None = None
    for raw in raw_tables:
        depth = header_depth(raw.rows)
        header = flatten_header(raw.rows[:depth], raw.width) if depth else None
        continuing = bool(tables and last) and _continues(tables[-1], last, raw, header)
        if not continuing:
            fallback = [f"column_{i + 1}" for i in range(raw.width)]
            tables.append(Table(header=header or fallback))
        target = tables[-1]
        target.rows.extend(_to_row(r, raw.page) for r in raw.rows[depth:] if any(r.cells))
        last = raw
    for table in tables:
        for number, row in enumerate(table.rows, start=1):
            row.number = number
    return [table for table in tables if table.rows]
