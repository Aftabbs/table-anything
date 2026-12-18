# Table Anything

Turn a PDF table into a CSV, and get a list of the rows you should not trust.

![A 4-page PDF table, one command, and four flagged rows with a picture of each](docs/demo.gif)

## Install

    pipx install table-anything

Or straight from the repo:

    pipx install git+https://github.com/Aftabbs/table-anything

Python 3.10 or newer. One runtime dependency, [pdfplumber](https://github.com/jsvine/pdfplumber).
Everything runs on your machine.

## Use

    table-anything fares.pdf

```
120 rows -> fares.csv, 4 rows flagged
report: fares.report.md
```

The report says what is wrong with each row, on which page, and shows the source row (pictures for the first 50 flagged rows of a table):

```
### Row 18 (page 1, CSV line 19)
- row-total: 'Fare (Rs) Total' says 319, the columns add to 219
```

| Option | What it does |
|---|---|
| `--pages 1-3,7` | Read only these pages |
| `--out DIR` | Write files here (default: current folder) |
| `--strategy text` | For tables without ruled lines. Less reliable |
| `--json` | Print a summary for scripts and agents |
| `--strict` | Exit 1 if any row is flagged or any table has a warning |
| `--no-crops` | Skip the row pictures |

Exit codes: `0` done, `1` flagged (only with `--strict`), `2` nothing extracted.

## What it does to the table

- Joins a table that continues across pages.
- Flattens stacked headers: `Fare (Rs)` over `Base` becomes `Fare (Rs) Base`.
- Removes footnote markers such as `*`, `†` and raised digits.
- Writes plain numbers: `12,34,567` becomes `1234567`, `(45.0)` becomes `-45.0`.
  Values with leading zeros, such as `00123`, stay as text.

## What it checks

| Check | A row is flagged when |
|---|---|
| `cell-count` | merged cells leave it with fewer cells than the header |
| `type` | a number or date column holds something else |
| `empty` | a value is missing in a column that is almost always filled |
| `duplicate` | it repeats an earlier row |
| `outlier` | a value is very far from the rest of its column |
| `row-total` | a "total" column does not equal the columns it adds up |
| `column-total` | a "Total" row does not equal the rows above it |

If `cell-count`, `type` or `empty` fails on more than half of a table, you get one warning that
the table was probably misread, not a flag on every row.

A flag means "look at this", not "this is wrong". No flags means the row passed these checks,
not that it is proven correct.

## Use it from Claude Code

[SKILL.md](SKILL.md) tells the agent to check every flagged row against its picture and to
report what it could not verify. Copy it into your skills folder:

    git clone https://github.com/Aftabbs/table-anything ~/.claude/skills/table-anything

## Samples

The [samples](samples) are made up and their errors are planted, so you can see each check fire.
These numbers come from `python scripts/measure.py` on a Windows laptop (times vary a little between runs):

| Sample | Pages | Rows | Rows flagged | Time |
|---|---|---|---|---|
| budget.pdf | 1 | 9 | 1 | 0.8 s |
| fares.pdf | 4 | 120 | 4 | 1.0 s |
| stock.pdf | 1 | 15 | 3 | 0.3 s |

## Limits

- Scanned pages have no text to read. Run OCR first (for example
  [ocrmypdf](https://github.com/ocrmypdf/OCRmyPDF)); the tool tells you when this is the case.
- Dense layouts such as railway timetables or very wide matrices are often read wrongly.
  Look for the warnings, and check the output.
- Long documents take time: roughly a second a page on a 65-page report I tried.
- A table that continues onto a page without repeating its header, and whose first row there is
  all text, is written as a separate table.

## Develop

    pip install -e ".[dev]"
    pytest

## Licence

MIT
