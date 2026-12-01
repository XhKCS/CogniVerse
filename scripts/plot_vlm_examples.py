#!/usr/bin/env python3
"""Contact sheet of real zero-shot outputs and gold labels."""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image


def shorten(value: str, width: int = 58, lines: int = 3) -> str:
    value = " ".join(value.split())
    return "\n".join(textwrap.wrap(value, width=width)[:lines]) or "（空）"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--rows", type=int, default=2)
    args = parser.parse_args()
    examples = json.loads(args.examples.read_text())["examples"]
    examples = examples[: args.columns * args.rows]
    figure, axes = plt.subplots(
        args.rows, args.columns, figsize=(4.0 * args.columns, 3.5 * args.rows)
    )
    figure.patch.set_facecolor("white")
    for axis in axes.flat:
        axis.axis("off")
    for axis, example in zip(axes.flat, examples, strict=False):
        image_path = args.data_root / example["image_path"]
        with Image.open(image_path) as image:
            axis.imshow(image.convert("L"), cmap="gray")
        axis.set_title(
            f"{example['sample_id'][-22:]} · {example['category']}",
            fontsize=8,
            loc="left",
            color="#1f1f1d",
        )
        axis.text(
            0.0,
            -0.08,
            f"gold: {shorten(example['gold'])}",
            transform=axis.transAxes,
            fontsize=6.4,
            va="top",
            color="#555555",
        )
        axis.text(
            0.0,
            -0.44,
            f"pred: {shorten(example['pred'])}",
            transform=axis.transAxes,
            fontsize=6.4,
            va="top",
            color="#8b2f2f",
        )
    figure.suptitle(
        "Qwen3-VL-4B zero-shot on internal val (real outputs, no repair)",
        x=0.02,
        ha="left",
        fontsize=11,
    )
    figure.tight_layout(rect=(0.01, 0.02, 0.99, 0.95))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output, dpi=180, facecolor="white")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
