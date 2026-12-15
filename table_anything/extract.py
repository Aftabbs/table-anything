"""Read ruled (or whitespace-aligned) tables out of a PDF with pdfplumber."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass

import pdfplumber
from pdfplumber.utils import extract_text

from .values import strip_footnote

SMALL_GLYPH = 0.8  # a glyph under 80% of the cell's main size is a superscript candidate


class ExtractError(Exception):
    """The PDF cannot be turned into tables; the message tells the user what to do."""


@dataclass
class RawRow:
    cells: list[str | None]  # None: the cell was swallowed by a merge across columns
    bbox: tuple[float, float, float, float]
    boxes: tuple = ()  # the real cell rectangles of this row


@dataclass
class RawTable:
    page: int
    rows: list[RawRow]
    first_on_page: bool = False
    last_on_page: bool = False

    @property
    def width(self) -> int:
        return len(self.rows[0].cells)


def _middle(char) -> float:
    return (char["top"] + char["bottom"]) / 2


class CharIndex:
    """A page's characters sorted by height, so each cell looks only at its own band."""

    def __init__(self, chars: list[dict]):
        self.order = sorted(range(len(chars)), key=lambda i: _middle(chars[i]))
        self.chars = chars
        self.middles = [_middle(chars[i]) for i in self.order]

    def inside(self, bbox) -> list[dict]:
        """Characters whose centre lies in the box, in the order the PDF drew them."""
        first = bisect_left(self.middles, bbox[1])
        last = bisect_right(self.middles, bbox[3])
        found = sorted(self.order[first:last])
        return [
            self.chars[i]
            for i in found
            if bbox[0] <= (self.chars[i]["x0"] + self.chars[i]["x1"]) / 2 <= bbox[2]
        ]


def cell_text(index: CharIndex, bbox) -> str:
    """Text of one cell, without neighbouring lines or raised footnote numbers."""
    inside = index.inside(bbox)
    visible = [c for c in inside if c["text"].strip()]
    if not visible:
        return ""
    size = max(c["size"] for c in visible)
    base = max(c["bottom"] for c in visible if c["size"] == size)

    def raised(c):
        return c["size"] < size * SMALL_GLYPH and c["bottom"] < base - size * 0.15

    text = extract_text([c for c in inside if not raised(c)]) or ""
    return strip_footnote(" ".join(text.split()))


def _overlaps(box, left: float, right: float) -> bool:
    return box[0] < right - 1 and box[2] > left + 1


def _fill_merged(row: RawRow, previous: RawRow, edges: list[float]) -> None:
    """Copy a label down into slots covered by a cell that spans several rows."""
    top = row.bbox[1]
    for index, value in enumerate(row.cells):
        if value is not None or previous.cells[index] is None:
            continue
        left, right = edges[index], edges[index + 1]
        beside = any(_overlaps(box, left, right) for box in row.boxes)
        above = any(_overlaps(b, left, right) and b[3] > top + 1 for b in previous.boxes)
        if not beside and (above or not previous.boxes):
            row.cells[index] = previous.cells[index]
            row.boxes += tuple(
                b for b in previous.boxes if _overlaps(b, left, right) and b[3] > top + 1
            )


def _read_table(index: CharIndex, table, number: int) -> RawTable:
    columns = sorted({cell[0] for cell in table.cells})
    edges = columns + [table.bbox[2]]
    rows: list[RawRow] = []
    for row in table.rows:
        present = tuple(c for c in row.cells if c is not None)
        cells: list[str | None] = [None] * len(columns)
        for cell in present:
            cells[columns.index(cell[0])] = cell_text(index, cell)
        raw = RawRow(cells=cells, bbox=row.bbox, boxes=present)
        if rows:
            _fill_merged(raw, rows[-1], edges)
        rows.append(raw)
    return RawTable(page=number, rows=rows)


def _page_tables(page, number: int, strategy: str) -> list[RawTable]:
    settings = {"vertical_strategy": strategy, "horizontal_strategy": strategy}
    found = sorted(page.find_tables(settings), key=lambda t: t.bbox[1])
    index = CharIndex(page.chars)
    tables = [_read_table(index, t, number) for t in found if t.rows]
    tables = [t for t in tables if t.width > 1 and len(t.rows) > 1]
    if tables:
        tables[0].first_on_page = True
        tables[-1].last_on_page = True
    return tables


def parse_pages(spec: str | None, total: int) -> list[int]:
    """Turn '1-3,7' into page numbers, rejecting anything outside the document."""
    if not spec:
        return list(range(1, total + 1))
    pages: set[int] = set()
    for part in spec.split(","):
        start, _, end = part.strip().partition("-")
        if not start.isdigit() or (end and not end.isdigit()):
            raise ExtractError(f"--pages: cannot read '{part}'. Use a form like 1-3,7.")
        first, last = int(start), int(end or start)
        if first < 1 or last > total or first > last:
            raise ExtractError(f"--pages: '{part}' is outside this {total}-page document.")
        pages.update(range(first, last + 1))
    return sorted(pages)


def read_pdf(path: str, pages: str | None = None, strategy: str = "lines"):
    """Return (tables, image_only_page_numbers)."""
    try:
        document = pdfplumber.open(path)
    except Exception as error:  # pdfminer raises many unrelated types
        raise ExtractError(f"Cannot open {path} as a PDF (damaged or password?).") from error
    with document:
        wanted = parse_pages(pages, len(document.pages))
        tables: list[RawTable] = []
        scanned: list[int] = []
        for number in wanted:
            page = document.pages[number - 1]
            if not page.chars and page.images:
                scanned.append(number)
                continue
            tables.extend(_page_tables(page, number, strategy))
            page.close()
    if scanned and len(scanned) == len(wanted):
        raise ExtractError(
            "This PDF is scanned images with no text layer, so it needs OCR first. "
            "Run it through an OCR tool such as ocrmypdf, then try again."
        )
    if not tables:
        hint = " Try --strategy text for tables without ruled lines." if strategy == "lines" else ""
        raise ExtractError("No tables found." + hint)
    return tables, scanned
