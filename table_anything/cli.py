"""Command line: table-anything file.pdf"""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .checks import run_checks, split_misreads
from .extract import ExtractError, read_pdf
from .model import Table
from .report import markdown_section, summary, write_crops, write_csv
from .stitch import stitch

EXIT_OK, EXIT_FLAGGED, EXIT_ERROR = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="table-anything",
        description="Turn PDF tables into CSV and report every row that failed a check.",
    )
    parser.add_argument("pdf", help="PDF file with a text layer")
    parser.add_argument("--pages", help="pages to read, for example 1-3,7")
    parser.add_argument("--out", default=".", help="output folder (default: current)")
    parser.add_argument(
        "--strategy",
        choices=("lines", "text"),
        default="lines",
        help="'lines' for ruled tables (default), 'text' for tables without lines",
    )
    parser.add_argument("--json", action="store_true", help="print a JSON summary for scripts")
    parser.add_argument("--strict", action="store_true", help="exit 1 if any row is flagged")
    parser.add_argument("--no-crops", action="store_true", help="skip pictures of flagged rows")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _write_table(table: Table, stem: str, args: argparse.Namespace) -> tuple[dict, str]:
    out = Path(args.out)
    csv_path = out / f"{stem}.csv"
    write_csv(table, csv_path)
    flags, warnings = split_misreads(table, run_checks(table))
    crops = {}
    if not args.no_crops:
        crops = write_crops(args.pdf, table, flags, out / f"{stem}.crops")
    section = markdown_section(table, flags, csv_path.name, crops, warnings)
    return summary(table, flags, csv_path, warnings), section


def convert(args: argparse.Namespace) -> dict:
    """Extract, check and write every table; return the run summary."""
    source = Path(args.pdf)
    if not source.is_file():
        raise ExtractError(f"No such file: {source}")
    raw, scanned = read_pdf(str(source), args.pages, args.strategy)
    tables = stitch(raw)
    if not tables:
        raise ExtractError("Found table outlines but no data rows in them.")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    heading = [f"# Check report: {source.name}", ""]
    if scanned:
        pages = ", ".join(map(str, scanned))
        heading += [f"**Not read:** page(s) {pages} are images with no text and need OCR.", ""]
    results, sections = [], []
    for position, table in enumerate(tables, start=1):
        stem = source.stem if position == 1 else f"{source.stem}.table{position}"
        result, section = _write_table(table, stem, args)
        results.append(result)
        sections.append(section)
    report = out / f"{source.stem}.report.md"
    report.write_text("\n".join(heading + sections), encoding="utf-8")
    return {"report": str(report), "pages_needing_ocr": scanned, "tables": results}


def print_text(result: dict) -> None:
    for table in result["tables"]:
        print(f"{table['rows']} rows -> {table['csv']}, {table['rows_flagged']} rows flagged")
        for warning in table["warnings"]:
            print(f"  warning: {warning}")
    if result["pages_needing_ocr"]:
        print(f"not read (need OCR): pages {result['pages_needing_ocr']}")
    print(f"report: {result['report']}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = convert(args)
    except (ExtractError, OSError) as error:
        print(f"table-anything: {error}", file=sys.stderr)
        return EXIT_ERROR
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print_text(result)
    flagged = any(t["rows_flagged"] or t["warnings"] for t in result["tables"])
    return EXIT_FLAGGED if args.strict and flagged else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
