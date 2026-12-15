"""Produce the numbers quoted in the README, from the bundled samples."""

import contextlib
import io
import json
import tempfile
import time
from pathlib import Path

from table_anything.cli import main

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def measure(pdf: Path) -> str:
    buffer = io.StringIO()
    with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(buffer):
        start = time.perf_counter()
        main([str(pdf), "--out", out, "--json"])
        seconds = time.perf_counter() - start
    tables = json.loads(buffer.getvalue())["tables"]
    rows = sum(t["rows"] for t in tables)
    pages = len({p for t in tables for p in t["pages"]})
    flagged = sum(t["rows_flagged"] for t in tables)
    return f"| {pdf.name} | {pages} | {rows} | {flagged} | {seconds:.1f} s |"


if __name__ == "__main__":
    print("| Sample | Pages | Rows | Rows flagged | Time |")
    print("|---|---|---|---|---|")
    for sample in sorted(SAMPLES.glob("*.pdf")):
        print(measure(sample))
