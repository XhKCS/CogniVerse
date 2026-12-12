#!/usr/bin/env python3
"""Render a fixed qualitative E5 panel: two selected formulas x seven conditions."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from cogniverse.common.files import read_jsonl
from cogniverse.data.degrade import CONDITION_ORDER

ROOT = Path(__file__).resolve().parents[1]
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def pick(selected: list[dict]) -> list[dict]:
    """Fixed structural rule, independent of model outputs."""
    nested = next(row for row in selected if "nested" in row["tags"])
    integral = next(row for row in selected if "integral_sum" in row["tags"])
    return [nested, integral]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "phase5" / "e5_examples.png")
    args = parser.parse_args()
    selected = list(read_jsonl(ROOT / "data" / "e5" / "selected.jsonl"))
    rows = pick(selected)
    font = ImageFont.truetype(str(FONT), 13) if FONT.is_file() else ImageFont.load_default()
    small = ImageFont.truetype(str(FONT), 11) if FONT.is_file() else font
    cell_w, cell_h, gap, margin = 230, 112, 8, 10
    width = margin * 2 + len(CONDITION_ORDER) * (cell_w + gap) - gap
    height = 34 + len(rows) * (cell_h + 44)
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    for column, condition in enumerate(CONDITION_ORDER):
        draw.text((margin + column * (cell_w + gap) + 4, 8), condition, fill="black", font=font)
    for row_index, row in enumerate(rows):
        y0 = 34 + row_index * (cell_h + 44)
        for column, condition in enumerate(CONDITION_ORDER):
            path = ROOT / "data" / "e5" / condition / "images" / f"{row['sample_id']}.png"
            with Image.open(path) as opened:
                image = opened.convert("L")
            x = margin + column * (cell_w + gap)
            draw.rectangle([x, y0, x + cell_w, y0 + cell_h], outline="#c9ced6", fill="#f7f8fa")
            preview = image.copy()
            preview.thumbnail((cell_w - 8, cell_h - 8), Image.Resampling.LANCZOS)
            sheet.paste(
                preview.convert("RGB"),
                (x + (cell_w - preview.width) // 2, y0 + (cell_h - preview.height) // 2),
            )
        draw.text(
            (margin, y0 + cell_h + 5),
            f"{row['sample_id']}  {row['latex_target']}",
            fill="#333333",
            font=small,
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
