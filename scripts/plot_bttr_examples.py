#!/usr/bin/env python3
"""Render a contact sheet of BTTR predictions against manifest gold labels."""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageOps

SURFACE = "#ffffff"
INK = "#191919"
MUTED = "#666666"
GRID = "#d9d9d9"
GREEN = "#006c10"
RED = "#dc3c3d"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def load_manifest(root: Path, split: str) -> dict[str, dict]:
    rows = read_jsonl(root / "manifests" / f"{split}.jsonl")
    return {row["sample_id"]: row for row in rows}


def select(
    predictions: list[dict], manifest: dict[str, dict], limit: int
) -> list[dict]:
    correct = [
        row
        for row in predictions
        if row["latex_pred"] == manifest[row["sample_id"]]["latex_target"]
    ]
    wrong = [
        row
        for row in predictions
        if row["latex_pred"] != manifest[row["sample_id"]]["latex_target"]
    ]
    correct.sort(key=lambda row: row["sample_id"])
    wrong.sort(key=lambda row: row["sample_id"])
    # Prefer structural diversity among correct examples.
    buckets: dict[str, list[dict]] = {}
    for row in correct:
        tags = manifest[row["sample_id"]].get("tags") or ["plain"]
        buckets.setdefault(tags[0], []).append(row)
    diverse = []
    while len(diverse) < min(limit // 2, len(correct)):
        progressed = False
        for tag in sorted(buckets):
            if buckets[tag] and len(diverse) < min(limit // 2, len(correct)):
                diverse.append(buckets[tag].pop(0))
                progressed = True
        if not progressed:
            break
    for row in correct:
        if len(diverse) >= limit // 2:
            break
        if row not in diverse:
            diverse.append(row)
    chosen = diverse + wrong[: limit - len(diverse)]
    return chosen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--split", choices=("train", "val"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", default="BTTR predictions")
    parser.add_argument("--subtitle", default="")
    parser.add_argument(
        "--ids", help="Comma-separated sample IDs; overrides selection."
    )
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()

    predictions = read_jsonl(args.predictions)
    manifest = load_manifest(args.data_root, args.split)
    if args.ids:
        index = {row["sample_id"]: row for row in predictions}
        chosen = [index[sid] for sid in args.ids.split(",")]
    else:
        chosen = select(predictions, manifest, args.limit)
    if not chosen:
        raise SystemExit("No predictions selected")

    columns = 4
    rows = max(1, (len(chosen) + columns - 1) // columns)
    fig = plt.figure(figsize=(4 * columns, 2.9 * rows + 1.3), facecolor=SURFACE)
    fig.suptitle(args.title, x=0.015, y=0.985, ha="left", fontsize=15, color=INK)
    if args.subtitle:
        fig.text(0.015, 0.945, args.subtitle, ha="left", fontsize=8.5, color=MUTED)

    top = 0.90
    row_height = 0.78 / rows
    for index, pred in enumerate(chosen):
        row_index, column = divmod(index, columns)
        x = 0.015 + column * 0.245
        y = top - (row_index + 1) * row_height + 0.08
        sample = manifest[pred["sample_id"]]
        image = Image.open(args.data_root / sample["image_path"]).convert("L")
        thumb = ImageOps.contain(image, (680, 560))
        canvas = Image.new("L", (720, 600), 255)
        canvas.paste(thumb, ((720 - thumb.width) // 2, (600 - thumb.height) // 2))
        axis = fig.add_axes([x, y, 0.22, 0.26])
        axis.imshow(canvas, cmap="gray", vmin=0, vmax=255, aspect="auto")
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_color(GRID)
        ok = pred["latex_pred"] == sample["latex_target"]
        status = "MATCH" if ok else "WRONG"
        sid = pred["sample_id"].replace("crohme_officialtrain_", "")
        fig.text(
            x,
            y - 0.004,
            f"{sid}  [{args.split}]  {status}",
            ha="left",
            va="top",
            fontsize=7.4,
            color=GREEN if ok else RED,
            family="monospace",
            weight="bold",
        )
        body = textwrap.fill("pred: " + pred["raw_output"], 60, break_long_words=True)
        body += "\n" + textwrap.fill(
            "gold: " + sample["latex_raw"], 60, break_long_words=True
        )
        fig.text(
            x,
            y - 0.022,
            body,
            ha="left",
            va="top",
            fontsize=6.6,
            color=MUTED,
            family="monospace",
            linespacing=1.25,
        )

    fig.savefig(args.output, dpi=170, facecolor=SURFACE)
    print(f"wrote {args.output} ({len(chosen)} examples)")
    print("chosen: " + ",".join(pred["sample_id"] for pred in chosen))


if __name__ == "__main__":
    main()
