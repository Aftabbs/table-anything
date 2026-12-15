"""Draw the sample PDFs. The data is made up and the errors in it are planted on purpose."""

import random
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
STYLES = getSampleStyleSheet()
GRID = [
    ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
    ("FONTSIZE", (0, 0), (-1, -1), 8),
    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
]


def build(path: Path, title: str, data: list, extra: list, repeat: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(path), pagesize=A4, invariant=1)
    table = Table(data, repeatRows=repeat, style=TableStyle(GRID + extra))
    note = Paragraph("Made-up sample data with planted errors.", STYLES["Italic"])
    document.build([Paragraph(title, STYLES["Heading2"]), note, Spacer(1, 8), table])


def fares(folder: Path = SAMPLES) -> None:
    """Four pages, a two-row header, footnote markers and four planted errors."""
    random.seed(7)
    head = [["Route", "Distance", "Fare (Rs)", "", ""], ["", "km", "Base", "Surcharge", "Total"]]
    rows = []
    for i in range(1, 121):
        km = 100 + i * 9
        base, extra = 60 + km // 2 + random.randint(0, 9), random.choice([20, 30, 45])
        rows.append([f"R-{i:03d}", f"{km:,}", f"{base:,}", str(extra), f"{base + extra:,}"])
    rows[6][1] += "*"
    rows[11][2] += " †"
    rows[17][4] = f"{int(rows[17][4].replace(',', '')) + 100:,}"  # total does not add up
    rows[41][2] = rows[41][2][:-1] + "O"  # letter O typed for a zero
    rows[77][3] = ""  # value left out
    rows[95][1] = "96,400"  # impossible distance
    spans = [
        ("SPAN", (2, 0), (4, 0)),
        ("SPAN", (0, 0), (0, 1)),
        ("ALIGN", (0, 0), (-1, 1), "CENTER"),
    ]
    build(folder / "fares.pdf", "Fare chart", head + rows, spans, repeat=2)


def budget(folder: Path = SAMPLES) -> None:
    """Indian digit grouping and a Total row that is wrong in one column."""
    head = [["Department", "2024", "2025", "2026"]]
    names = ["Water", "Roads", "Health", "Schools", "Transport", "Parks", "Waste", "Power"]
    values = [[(i + 2) * 123_456 + year * 7_000 for year in range(3)] for i in range(len(names))]
    rows = [[n, *[indian(v) for v in row]] for n, row in zip(names, values, strict=True)]
    totals = [sum(column) for column in zip(*values, strict=True)]
    totals[1] += 50_000
    rows.append(["Total", *[indian(v) for v in totals]])
    build(folder / "budget.pdf", "Department spending (Rs)", head + rows, [])


def stock(folder: Path = SAMPLES) -> None:
    """A duplicated row, a word in a number column and a row with two cells merged."""
    head = [["Item", "Received", "Quantity", "Unit price"]]
    rows = [
        [f"Part {chr(65 + i)}", f"{i + 1:02d}/11/2026", str(40 + i * 3), f"{12 + i}.50"]
        for i in range(14)
    ]
    rows[4][2] = "twelve"
    rows.insert(8, list(rows[7]))
    rows[11] = [rows[11][0], rows[11][1], "back-ordered until January", ""]
    spans = [("SPAN", (2, 12), (3, 12))]
    build(folder / "stock.pdf", "Stock received", head + rows, spans)


def indian(number: int) -> str:
    text = str(number)
    head, tail = text[:-3], text[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([g for g in [head, *groups, tail] if g])


if __name__ == "__main__":
    fares()
    budget()
    stock()
    print(f"samples written to {SAMPLES}")
