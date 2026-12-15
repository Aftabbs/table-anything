"""Build docs/demo.gif and docs/social.png from a real run on samples/fares.pdf."""

import contextlib
import io
import os
import tempfile
from pathlib import Path

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

from table_anything.cli import main

ROOT = Path(__file__).resolve().parent.parent
BACKGROUND, PANEL = "#0d1117", "#161b22"
TEXT, MUTED, GOOD, BAD = "#e6edf3", "#9da7b3", "#7ee787", "#ffa198"
SIZE = (1200, 675)


def font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont:
    names = ["consola.ttf", "DejaVuSansMono.ttf"] if mono else ["segoeui.ttf", "DejaVuSans.ttf"]
    for name in names:
        with contextlib.suppress(OSError):
            return ImageFont.truetype(name, size)
    return ImageFont.load_default(size)


def run_tool() -> tuple[list[str], list[tuple[str, Image.Image]]]:
    """Return the real terminal output and the flagged (reason, source picture) pairs."""
    buffer = io.StringIO()
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            with contextlib.redirect_stdout(buffer):
                main([str(ROOT / "samples" / "fares.pdf")])
            report = Path("fares.report.md").read_text(encoding="utf-8")
            flags = []
            for block in report.split("### Row ")[1:]:
                number = block.split()[0]
                reason = next(line for line in block.splitlines() if line.startswith("- **"))
                picture = Image.open(f"fares.crops/row{number}.png").convert("RGB")
                flags.append((f"row {number}: {reason.split('**: ')[1]}", picture.copy()))
        finally:
            os.chdir(previous)
    return buffer.getvalue().splitlines(), flags


def source_page() -> Image.Image:
    with pdfplumber.open(ROOT / "samples" / "fares.pdf") as document:
        image = document.pages[0].to_image(resolution=90).original.convert("RGB")
    width, height = image.size
    return image.crop((int(width * 0.12), int(height * 0.08), int(width * 0.88), int(height * 0.7)))


def frame(title: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", SIZE, BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.text((48, 32), title, font=font(34), fill=TEXT)
    return image, draw


def terminal(draw: ImageDraw.ImageDraw, lines: list[str]) -> None:
    draw.rounded_rectangle((48, 100, 1152, 290), radius=10, fill=PANEL)
    draw.text((72, 124), "$ table-anything fares.pdf", font=font(24, mono=True), fill=TEXT)
    for index, line in enumerate(lines):
        draw.text((72, 172 + index * 40), line, font=font(24, mono=True), fill=GOOD)


def gif_frames() -> tuple[list[Image.Image], list[int]]:
    output, flags = run_tool()
    first, draw = frame("A 4-page table in a PDF. Which of the 120 rows are wrong?")
    page = source_page()
    page.thumbnail((1100, 540))
    first.paste(page, ((SIZE[0] - page.width) // 2, 100))
    second, draw = frame("One command")
    terminal(draw, output)
    third, draw = frame("Every doubtful row, with its source")
    for index, (reason, crop) in enumerate(flags):
        top = 100 + index * 138
        draw.text((48, top), reason, font=font(24), fill=BAD)
        crop.thumbnail((1100, 80))
        third.paste(crop, (48, top + 42))
    draw.text(
        (48, 640), "Sample data is made up; the errors are planted.", font=font(20), fill=MUTED
    )
    return [first, second, third], [2600, 2600, 5000]


def social_card() -> Image.Image:
    image = Image.new("RGB", (1280, 640), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.text((80, 110), "Table Anything", font=font(92), fill=TEXT)
    draw.text((80, 260), "PDF table to CSV,", font=font(48), fill=MUTED)
    draw.text((80, 325), "plus the rows you should not trust.", font=font(48), fill=MUTED)
    draw.rounded_rectangle((80, 450, 1200, 540), radius=10, fill=PANEL)
    draw.text(
        (108, 476), "120 rows -> fares.csv, 4 rows flagged", font=font(34, mono=True), fill=GOOD
    )
    return image


if __name__ == "__main__":
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    frames, durations = gif_frames()
    frames[0].save(
        docs / "demo.gif",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    social_card().save(docs / "social.png")
    print("wrote docs/demo.gif and docs/social.png")
