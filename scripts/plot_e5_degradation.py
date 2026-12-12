#!/usr/bin/env python3
"""Plot the frozen E5 degradation results (Norm-EM, failure, structure drops)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SURFACE = "#ffffff"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SERIES = {
    "bttr": ("#257de0", "M1 BTTR"),
    "qwen3vl_zero": ("#f47230", "M2 Qwen zero-shot"),
    "qwen3vl_lora": ("#00b894", "M3 Qwen LoRA"),
}
TYPES = (
    ("blur", "Gaussian blur", ("clean", "blur_light", "blur_heavy")),
    ("rotate", "Rotation", ("clean", "rotate_light", "rotate_heavy")),
    ("illumination", "Illumination / shadow", ("clean", "illumination_light", "illumination_heavy")),
)
STRUCTURES = (
    ("integral_sum", "integral/sum"),
    ("root", "root"),
    ("fraction", "fraction"),
    ("superscript", "superscript"),
    ("subscript", "subscript"),
    ("plain", "plain"),
)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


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


def robust_plot(results: dict, output: Path) -> None:
    figure, axes = plt.subplots(
        2, 3, figsize=(12.6, 7.2), sharex=True, sharey="row"
    )
    figure.patch.set_facecolor(SURFACE)
    models = [key for key in SERIES if key in results["models"]]
    for column, (kind, title, conditions) in enumerate(TYPES):
        for row, field in enumerate(("norm_em", "failure_rate")):
            axis = axes[row, column]
            for model_index, model in enumerate(models):
                color, label = SERIES[model]
                values = [
                    results["models"][model]["conditions"][condition]["metrics"][field]
                    * 100
                    for condition in conditions
                ]
                axis.plot(
                    range(len(conditions)),
                    values,
                    color=color,
                    linewidth=2.0,
                    marker="o",
                    markersize=5.5,
                    label=label,
                )
                if row == 0:
                    axis.annotate(
                        f"{values[-1]:.1f}",
                        (len(conditions) - 1, values[-1]),
                        xytext=(7, (model_index - 1) * 7),
                        textcoords="offset points",
                        va="center",
                        fontsize=8,
                        color=INK,
                    )
            axis.set_xticks(range(len(conditions)))
            axis.set_xticklabels(["clean", "light", "heavy"])
            axis.set_xlim(-0.25, len(conditions) - 0.55)
            upper = max(
                results["models"][model]["conditions"][condition]["metrics"][field]
                * 100
                for model in models
                for condition in conditions
            )
            axis.set_ylim(0, min(100, max(10, upper * 1.25 + 2)))
            if row == 0:
                axis.set_title(title, fontsize=10, color=INK, loc="left")
            if column == 0:
                axis.set_ylabel(
                    "Norm-EM (%)" if row == 0 else "Failure rate (%)",
                    color=MUTED,
                    fontsize=9,
                )
            style(axis)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.905),
        ncol=3,
        frameon=False,
        fontsize=9,
        labelcolor=MUTED,
    )
    figure.suptitle(
        "E5: synthetic degradation of the same 200 test2019 formulas",
        x=0.055,
        y=0.99,
        ha="left",
        fontsize=13,
        color=INK,
    )
    figure.text(
        0.055,
        0.945,
        "Repeated measures, not independent N · light = σ0.7 / ±5° / gamma 0.85 · heavy = σ1.5 / ±12° / gamma 0.65",
        ha="left",
        fontsize=8,
        color=MUTED,
    )
    figure.tight_layout(rect=(0.04, 0.02, 0.99, 0.87))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=180, facecolor=SURFACE)
    figure.savefig(output.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(figure)


def structure_plot(results: dict, output: Path) -> None:
    models = [key for key in SERIES if key in results["models"]]
    figure, axis = plt.subplots(figsize=(9.6, 4.8))
    figure.patch.set_facecolor(SURFACE)
    y = np.arange(len(STRUCTURES))
    height = 0.24
    for index, model in enumerate(models):
        color, label = SERIES[model]
        values = []
        for key, _ in STRUCTURES:
            entry = results["models"][model]["structure"].get(key)
            if entry is None:
                values.append(0.0)
                continue
            degraded = [
                entry["conditions"][condition]["delta_vs_clean"]
                for condition in ("blur_heavy", "illumination_heavy")
                if condition in entry["conditions"]
            ]
            values.append(100 * float(np.mean(degraded)) if degraded else 0.0)
        offset = (index - (len(models) - 1) / 2) * height
        axis.barh(
            y + offset,
            values,
            height=height,
            color=color,
            label=label,
            edgecolor=SURFACE,
            linewidth=2,
        )
    axis.axvline(0, color=AXIS, linewidth=1)
    axis.set_yticks(y)
    axis.set_yticklabels([label for _, label in STRUCTURES])
    axis.invert_yaxis()
    axis.set_xlabel("Mean Δ Norm-EM on heavy blur + heavy illumination (pp)", color=MUTED)
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color(AXIS)
    axis.tick_params(colors=MUTED, labelsize=8)
    axis.legend(frameon=False, fontsize=8, labelcolor=MUTED, loc="lower left")
    axis.set_title(
        "E5: structure-specific damage under heavy blur + heavy illumination",
        fontsize=10,
        color=INK,
        loc="left",
    )
    figure.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=180, facecolor=SURFACE)
    figure.savefig(output.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results",
        type=Path,
        default=ROOT / "results" / "summary" / "e5_degradation_results.json",
    )
    parser.add_argument("--out-dir", type=Path, default=ROOT / "reports" / "phase5")
    args = parser.parse_args()
    results = read_json(args.results)
    robust_plot(results, args.out_dir / "e5_degradation.png")
    structure_plot(results, args.out_dir / "e5_structure_drop.png")
    print(f"wrote {args.out_dir}/e5_degradation.png and e5_structure_drop.png")


if __name__ == "__main__":
    main()
