import csv
import json

import pytest
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from table_anything.cli import main


def run(pdf, out, *extra, capsys=None):
    code = main([str(pdf), "--out", str(out), "--json", *extra])
    output = capsys.readouterr()
    return code, json.loads(output.out) if output.out else output.err


def flagged(result):
    return {(f["row"], f["check"]) for f in result["tables"][0]["flags"]}


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def test_stitches_pages_and_finds_every_planted_error(samples, tmp_path, capsys):
    code, result = run(samples / "fares.pdf", tmp_path, capsys=capsys)
    table = result["tables"][0]
    assert code == 0
    assert len(result["tables"]) == 1 and table["rows"] == 120 and table["pages"] == [1, 2, 3, 4]
    assert table["columns"][2] == "Fare (Rs) Base"
    assert flagged(result) == {(18, "row-total"), (42, "type"), (78, "empty"), (96, "outlier")}
    rows = read_csv(tmp_path / "fares.csv")
    assert rows[7][1] == "163" and "†" not in rows[12][2]
    assert (tmp_path / "fares.crops" / "row18.png").is_file()


def test_reads_indian_grouping_and_a_wrong_total(samples, tmp_path, capsys):
    _, result = run(samples / "budget.pdf", tmp_path, capsys=capsys)
    assert flagged(result) == {(9, "column-total")}
    assert read_csv(tmp_path / "budget.csv")[1] == ["Water", "246912", "253912", "260912"]


def test_finds_duplicate_text_and_merged_cells(samples, tmp_path, capsys):
    code, result = run(samples / "stock.pdf", tmp_path, "--strict", capsys=capsys)
    assert code == 1
    assert flagged(result) == {(5, "type"), (9, "duplicate"), (12, "cell-count"), (12, "type")}


def test_image_only_pdf_says_it_needs_ocr(tmp_path, capsys):
    from PIL import Image

    scan = tmp_path / "scan.pdf"
    page = canvas.Canvas(str(scan))
    page.drawImage(ImageReader(Image.new("RGB", (200, 200), "gray")), 50, 500)
    page.save()
    code, error = run(scan, tmp_path, capsys=capsys)
    assert code == 2 and "needs OCR" in error


@pytest.mark.parametrize("extra, message", [(["--pages", "9"], "outside"), ([], "No such file")])
def test_bad_input_gives_a_plain_message(samples, tmp_path, capsys, extra, message):
    pdf = samples / "fares.pdf" if extra else tmp_path / "missing.pdf"
    code, error = run(pdf, tmp_path, *extra, capsys=capsys)
    assert code == 2 and message in error


def test_plain_output_names_the_csv_and_the_flag_count(samples, tmp_path, capsys):
    assert main([str(samples / "fares.pdf"), "--out", str(tmp_path), "--no-crops"]) == 0
    output = capsys.readouterr().out
    assert "120 rows -> " in output and "4 rows flagged" in output
    assert not (tmp_path / "fares.crops").exists()


def test_table_without_lines_suggests_the_text_strategy(tmp_path, capsys):
    pdf = tmp_path / "prose.pdf"
    page = canvas.Canvas(str(pdf))
    page.drawString(50, 500, "No table here.")
    page.save()
    code, error = run(pdf, tmp_path, capsys=capsys)
    assert code == 2 and "--strategy text" in error


def test_drops_raised_footnote_digits(tmp_path, capsys):
    pdf = tmp_path / "notes.pdf"
    page = canvas.Canvas(str(pdf))
    page.grid([50, 150, 250], [500, 520, 540])
    page.setFont("Helvetica", 10)
    page.drawString(55, 526, "name")
    page.drawString(155, 526, "amount")
    page.drawString(55, 506, "rent")
    page.drawString(155, 506, "1200")
    page.setFont("Helvetica", 6)
    page.drawString(178, 511, "2")
    page.save()
    code, _ = run(pdf, tmp_path, capsys=capsys)
    assert code == 0 and read_csv(tmp_path / "notes.csv")[1] == ["rent", "1200"]
