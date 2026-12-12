#!/usr/bin/env python3
"""Generate a val-only visual/quantitative calibration sheet for E5.

The E5 transform parameters are frozen in ``cogniverse.data.degrade``.  This
script does not tune on test: it samples a few val formulas, applies every
condition, and records legibility diagnostics plus a contact sheet for human
inspection before the official-test subset is generated.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from cogniverse.common.files import read_jsonl, write_json
from cogniverse.data.degrade import CONDITION_ORDER, CONDITIONS, degrade

ROOT = Path(__file__).resolve().parents[1]
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def primary(tags: list[str]) -> str:
    for tag in ("integral_sum", "root", "fraction", "superscript", "subscript"):
        if tag in tags:
            return tag
    return "plain"


def diagnostics(image: Image.Image) -> dict:
    array = np.asarray(image.convert("L"), dtype=np.float32)
    background = float(np.median(array))
    ink = float(np.percentile(array, 5))
    high = float(np.percentile(array, 95))
    return {
        "width": image.width,
        "height": image.height,
        "background_median": background,
        "ink_p05": ink,
        "p95": high,
        "contrast": (high - ink) / max(1.0, high + ink),
        "midtone_fraction": float(((array > 16) & (array < 239)).mean()),
        "edge_variance": float(np.var(np.diff(array, axis=1))) if image.width > 1 else 0.0,
        "black_fraction": float((array < 16).mean()),
    }


def scale_to(image: Image.Image, width: int, height: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((width, height), Image.Resampling.LANCZOS)
    return copy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "phase5")
    args = parser.parse_args()
    rows = list(read_jsonl(ROOT / "data" / "manifests" / "val.jsonl"))
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[primary(row["tags"])].append(row)
    picked = [groups[key][0] for key in ("fraction", "root", "integral_sum", "superscript", "subscript", "plain")]
    picked = picked[: args.n]

    font = ImageFont.truetype(str(FONT), 13) if FONT.is_file() else ImageFont.load_default()
    small = ImageFont.truetype(str(FONT), 11) if FONT.is_file() else font
    cell_w, cell_h, gap, margin = 230, 112, 8, 10
    header = 46
    width = margin * 2 + len(CONDITION_ORDER) * (cell_w + gap) - gap
    height = header + len(picked) * (cell_h + 46)
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    for column, condition in enumerate(CONDITION_ORDER):
        x = margin + column * (cell_w + gap)
        draw.text((x + 4, 8), condition, fill="black", font=font)

    records = []
    for row_index, row in enumerate(picked):
        y0 = header + row_index * (cell_h + 46)
        with open(ROOT / "data" / row["image_path"], "rb") as file:
            source = Image.open(file).convert("L")
        for column, condition in enumerate(CONDITION_ORDER):
            result = degrade(source, condition, sample_id=row["sample_id"], seed=args.seed)
            image = result.image
            records.append(
                {
                    "sample_id": row["sample_id"],
                    "condition": condition,
                    "params": result.params,
                    "diagnostics": diagnostics(image),
                }
            )
            x = margin + column * (cell_w + gap)
            draw.rectangle(
                [x, y0, x + cell_w, y0 + cell_h],
                outline="#c9ced6",
                width=1,
                fill="#f7f8fa",
            )
            preview = scale_to(image, cell_w - 8, cell_h - 8)
            px = x + (cell_w - preview.width) // 2
            py = y0 + (cell_h - preview.height) // 2
            sheet.paste(preview.convert("RGB"), (px, py))
        draw.text((margin, y0 + cell_h + 6), f"{row['sample_id']}  {row['latex_target']}", fill="#333333", font=small)

    output_png = args.out / "e5_val_calibration.png"
    output_json = args.out / "e5_val_calibration.json"
    args.out.mkdir(parents=True, exist_ok=True)
    sheet.save(output_png)
    write_json(
        output_json,
        {
            "source": "data/manifests/val.jsonl",
            "seed": args.seed,
            "conditions": {key: CONDITIONS[key] for key in CONDITION_ORDER},
            "samples": picked,
            "records": records,
        },
    )
    print(f"wrote {output_png} and {output_json}")


if __name__ == "__main__":
    main()
