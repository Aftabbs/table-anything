"""Write the CSV, the markdown report, source crops and the JSON summary."""

import csv
from pathlib import Path

import pdfplumber

from .model import Flag, Table
from .values import to_csv_value

CROP_RESOLUTION = 150
MAX_CROPS = 50
PADDING = 3


def write_csv(table: Table, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow([to_csv_value(name) for name in table.header])
        writer.writerows([to_csv_value(cell) for cell in row.cells] for row in table.rows)


def write_crops(pdf: str, table: Table, flags: list[Flag], folder: Path) -> dict[int, str]:
    """Save a picture of each flagged source row; return {row number: relative path}."""
    wanted = sorted({f.row for f in flags})[:MAX_CROPS]
    if not wanted:
        return {}
    folder.mkdir(parents=True, exist_ok=True)
    saved = {}
    with pdfplumber.open(pdf) as document:
        for number in wanted:
            row = table.rows[number - 1]
            page = document.pages[row.page - 1]
            x0, top, x1, bottom = row.bbox
            box = (
                max(x0 - PADDING, 0),
                max(top - PADDING, 0),
                min(x1 + PADDING, page.width),
                min(bottom + PADDING, page.height),
            )
            target = folder / f"row{number}.png"
            page.crop(box).to_image(resolution=CROP_RESOLUTION).save(target)
            saved[number] = f"{folder.name}/{target.name}"
    return saved


def _escape(text: str) -> str:
    """Keep PDF text from turning into markdown links or HTML inside the report."""
    for old, new in (("&", "&amp;"), ("<", "&lt;"), ("|", "\\|"), ("`", "'"), ("[", "\\[")):
        text = text.replace(old, new)
    return text


def _row_section(table: Table, flags: list[Flag], number: int, crop: str | None) -> list[str]:
    row = table.rows[number - 1]
    lines = [f"### Row {number} (page {row.page}, CSV line {number + 1})", ""]
    lines.extend(f"- **{f.check}**: {_escape(f.reason)}" for f in flags if f.row == number)
    pairs = zip(table.header, row.cells, strict=True)
    lines.extend(["", "Values: " + "; ".join(f"{_escape(h)}={_escape(c)}" for h, c in pairs)])
    if crop:
        lines.extend(["", f"![row {number} in the source PDF](<{crop}>)"])
    return [*lines, ""]


def markdown_section(
    table: Table, flags: list[Flag], csv_name: str, crops: dict, warnings: list[str]
) -> str:
    flagged = sorted({f.row for f in flags})
    pages = ", ".join(str(p) for p in table.pages)
    lines = [
        f"## {csv_name}",
        "",
        f"{len(table.rows)} rows from page(s) {pages}. **{len(flagged)} rows flagged.**",
        "",
    ]
    lines.extend(f"> Warning: {_escape(w)}\n" for w in warnings)
    for number in flagged:
        lines.extend(_row_section(table, flags, number, crops.get(number)))
    return "\n".join(lines)


def summary(table: Table, flags: list[Flag], csv_path: Path, warnings: list[str]) -> dict:
    return {
        "csv": str(csv_path),
        "rows": len(table.rows),
        "pages": table.pages,
        "columns": table.header,
        "rows_flagged": len({f.row for f in flags}),
        "warnings": warnings,
        "flags": [
            {"row": f.row, "page": f.page, "check": f.check, "reason": f.reason} for f in flags
        ],
    }
