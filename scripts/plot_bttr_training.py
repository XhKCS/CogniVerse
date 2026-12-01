#!/usr/bin/env python3
"""Plot BTTR training loss and internal-val Norm-EM from a run directory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

SURFACE = "#ffffff"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BLUE = "#257de0"
RAW = "#c2c2c2"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def ema(values: list[float], weight: float) -> list[float]:
    if not values:
        return []
    result = [values[0]]
    for value in values[1:]:
        result.append(result[-1] * (1 - weight) + value * weight)
    return result


def style(axis) -> None:
    axis.set_facecolor(SURFACE)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color(AXIS)
    axis.tick_params(colors=MUTED, labelsize=8)
    axis.xaxis.label.set_color(MUTED)
    axis.yaxis.label.set_color(MUTED)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", default="BTTR training")
    parser.add_argument("--subtitle", default="")
    parser.add_argument("--ema", type=float, default=0.02)
    parser.add_argument(
        "--loss-scale",
        type=float,
        default=1.0,
        help="Multiply step losses; Lightning scales accumulation losses by 1/grad_accum.",
    )
    args = parser.parse_args()

    steps = read_jsonl(args.run / "steps.jsonl")
    steps = [row for row in steps if row.get("loss") is not None]
    summary = json.loads((args.run / "summary.json").read_text())
    epochs = [
        row
        for row in summary.get("epoch_metrics", [])
        if row.get("val_norm_em") is not None
    ]

    figure, (left, right) = plt.subplots(
        1, 2, figsize=(11.5, 4.1), gridspec_kw={"width_ratios": [1.55, 1]}
    )
    figure.patch.set_facecolor(SURFACE)

    x = [row["step"] for row in steps]
    y = [row["loss"] * args.loss_scale for row in steps]
    left.plot(x, y, color=RAW, linewidth=0.6, alpha=0.9, label="per-step loss")
    smooth = ema(y, args.ema)
    left.plot(x, smooth, color=BLUE, linewidth=2.0, label=f"EMA ({args.ema:g})")
    if x:
        left.annotate(
            f"EMA {smooth[-1]:.4f}",
            (x[-1], smooth[-1]),
            xytext=(-6, 8),
            textcoords="offset points",
            ha="right",
            fontsize=8,
            color=BLUE,
        )
    left.set_yscale("log")
    left.set_xlabel("global optimizer step")
    left.set_ylabel("training loss (log scale)")
    left.set_title(
        "Bidirectional cross-entropy"
        + (f" (×{args.loss_scale:g} corrected)" if args.loss_scale != 1 else ""),
        fontsize=10,
        color=INK,
        loc="left",
    )
    left.legend(frameon=False, fontsize=8, labelcolor=MUTED, loc="upper right")
    style(left)

    if epochs:
        ex = [row["global_step"] for row in epochs]
        ey = [row["val_norm_em"] for row in epochs]
        right.plot(ex, ey, color=BLUE, linewidth=2.0, marker="o", markersize=5)
        best = max(ey)
        if all(value == 0 for value in ey):
            right.text(
                0.03,
                0.88,
                f"all {len(ey)} validations: Norm-EM = 0.000",
                transform=right.transAxes,
                fontsize=8,
                color=BLUE,
            )
        else:
            best_index = ey.index(best)
            right.annotate(
                f"best {best:.3f} @ step {ex[best_index]}",
                (ex[best_index], ey[best_index]),
                xytext=(-8, 12),
                textcoords="offset points",
                ha="right",
                fontsize=8,
                color=BLUE,
            )
        right.set_ylim(-0.02, max(0.12, best * 1.25 + 0.02))
    right.set_xlabel("global optimizer step")
    right.set_ylabel("internal val Norm-EM")
    right.set_title(
        f"Checkpoint metric ({len(epochs)} validations)",
        fontsize=10,
        color=INK,
        loc="left",
    )
    style(right)

    figure.suptitle(args.title, x=0.06, y=0.985, ha="left", fontsize=13, color=INK)
    if args.subtitle:
        figure.text(0.06, 0.915, args.subtitle, ha="left", fontsize=9, color=MUTED)
    figure.text(
        0.06,
        0.02,
        f"status={summary.get('status')} · epochs={summary.get('epochs_completed')} · "
        f"updates={summary.get('global_step')} · micro-batches={summary.get('steps')} · "
        f"best={summary.get('best_score')}",
        ha="left",
        fontsize=8,
        color=MUTED,
    )
    figure.tight_layout(rect=(0.04, 0.06, 0.98, 0.88))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output, dpi=160, facecolor=SURFACE)
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
