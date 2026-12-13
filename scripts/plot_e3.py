#!/usr/bin/env python3
"""Plot E3 structure/length/error-type summaries from frozen outputs."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase5"
SURFACE = "#ffffff"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
COLORS = {
    "bttr": ("#257de0", "M1 BTTR"),
    "qwen3vl_zero": ("#f47230", "M2 Qwen zero-shot"),
    "qwen3vl_lora": ("#00b894", "M3 Qwen LoRA"),
    "bttr_seed7": ("#8a8f98", "AUX BTTR seed7"),
}
TAGS = ("integral_sum", "subscript", "nested", "superscript", "fraction", "root", "plain")
LENGTHS = ("short(<=8)", "medium(9-19)", "long(>=20)")
TYPES = ("substitution", "missing", "extra", "structure", "invalid_truncated")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def style(axis) -> None:
    axis.set_facecolor(SURFACE)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color(AXIS)
    axis.tick_params(colors=MUTED, labelsize=8)


def structure_plot(rows: list[dict], corpus: str, split: str, output: Path, title: str) -> None:
    selected = [row for row in rows if row["corpus"] == corpus and row["split"] == split and row["group_type"] == "tag"]
    models = [key for key in COLORS if any(row["model"] == key for row in selected)]
    groups = [tag for tag in TAGS if any(row["group"] == tag for row in selected)]
    figure, axis = plt.subplots(figsize=(9.5, 4.8))
    figure.patch.set_facecolor(SURFACE)
    height = 0.8 / max(1, len(models))
    for index, model in enumerate(models):
        color, label = COLORS[model]
        values = []
        for group in groups:
            match = next((row for row in selected if row["model"] == model and row["group"] == group), None)
            values.append(float(match["norm_em"]) * 100 if match else 0.0)
        axis.barh(
            np.arange(len(groups)) + (index - (len(models) - 1) / 2) * height,
            values,
            height=height,
            color=color,
            label=label,
            edgecolor=SURFACE,
            linewidth=1.5,
        )
    axis.set_yticks(range(len(groups)))
    axis.set_yticklabels(groups)
    axis.invert_yaxis()
    axis.set_xlim(0, 100)
    axis.set_xlabel("Norm-EM (%)", color=MUTED)
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.legend(frameon=False, fontsize=8, labelcolor=MUTED, loc="upper right")
    axis.set_title(title, fontsize=10, color=INK, loc="left")
    style(axis)
    figure.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=180, facecolor=SURFACE)
    figure.savefig(output.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(figure)


def length_plot(rows: list[dict], corpus: str, split: str, output: Path, title: str) -> None:
    selected = [row for row in rows if row["corpus"] == corpus and row["split"] == split and row["group_type"] == "length_train"]
    models = [key for key in COLORS if any(row["model"] == key for row in selected)]
    figure, axis = plt.subplots(figsize=(8.8, 4.2))
    figure.patch.set_facecolor(SURFACE)
    x = np.arange(len(LENGTHS))
    width = 0.8 / max(1, len(models))
    for index, model in enumerate(models):
        color, label = COLORS[model]
        values = []
        for length in LENGTHS:
            match = next((row for row in selected if row["model"] == model and row["group"] == length), None)
            values.append(float(match["norm_em"]) * 100 if match else 0.0)
        axis.bar(x + (index - (len(models) - 1) / 2) * width, values, width, color=color, label=label, edgecolor=SURFACE, linewidth=1.5)
        for xpos, value in zip(x + (index - (len(models) - 1) / 2) * width, values):
            axis.text(xpos, value + 1.5, f"{value:.1f}", ha="center", va="bottom", fontsize=7, color=INK)
    axis.set_xticks(x)
    axis.set_xticklabels([label.replace("short", "short\n") for label in LENGTHS])
    axis.set_ylim(0, 100)
    axis.set_ylabel("Norm-EM (%)", color=MUTED)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.legend(frameon=False, fontsize=8, labelcolor=MUTED, ncol=4, loc="upper right")
    axis.set_title(title, fontsize=10, color=INK, loc="left")
    style(axis)
    figure.tight_layout()
    figure.savefig(output, dpi=180, facecolor=SURFACE)
    figure.savefig(output.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(figure)


def error_plot(output: Path) -> None:
    rows = [row for row in read_csv(ROOT / "reports" / "phase5" / "e3_error_auto.csv") if row["corpus"] == "E1"]
    models = [model for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora") if any(row["model"] == model for row in rows)]
    counts = {model: Counter() for model in models}
    for row in rows:
        for kind in row["auto_types"].split("|"):
            if kind:
                counts[row["model"]][kind] += 1
    figure, axis = plt.subplots(figsize=(9.2, 4.4))
    figure.patch.set_facecolor(SURFACE)
    bottoms = np.zeros(len(models))
    palette = ("#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647")
    for kind, color in zip(TYPES, palette):
        values = np.array([counts[model][kind] for model in models])
        axis.barh(models, values, left=bottoms, color=color, label=kind, edgecolor=SURFACE, linewidth=1.5)
        bottoms += values
    axis.set_xlabel("error count (multi-label)", color=MUTED)
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.legend(frameon=False, fontsize=8, labelcolor=MUTED, ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.35))
    axis.set_title("E1 auto error types (all 5,230 errors)", fontsize=10, color=INK, loc="left")
    style(axis)
    figure.tight_layout()
    figure.savefig(output, dpi=180, facecolor=SURFACE)
    figure.savefig(output.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(figure)


def cross_plot(output: Path) -> None:
    data = json.loads((ROOT / "results" / "summary" / "error_analysis.json").read_text())
    # Existing both-VLM counts; the M1 bucket is computed from the same frozen E1 metrics.
    both = data["cross_model"]["qwen3vl_lora_vs_qwen3vl_zero"]
    from cogniverse.common.files import read_jsonl
    def load(model):
        out = {}
        for split in ("test2014", "test2016", "test2019"):
            path = ROOT / "results" / "runs" / f"phase5-e1-{model}-{split}" / "scored" / "sample_metrics.jsonl"
            out.update({row["sample_id"]: row for row in read_jsonl(path)})
        return out
    m1, m2, m3 = load("bttr"), load("qwen3vl_zero"), load("qwen3vl_lora")
    ids = set(m1)
    counts = {
        "both_vlm_correct": both["both_correct"],
        "only_M3": both["only_left"],
        "only_M2": both["only_right"],
        "both_wrong": both["both_wrong"],
        "M1 correct, both VLM wrong": sum(m1[sid]["norm_match"] and not m2[sid]["norm_match"] and not m3[sid]["norm_match"] for sid in ids),
    }
    figure, axis = plt.subplots(figsize=(8.8, 3.8))
    figure.patch.set_facecolor(SURFACE)
    labels = list(counts)
    values = [counts[key] for key in labels]
    axis.barh(labels, values, color="#257de0", edgecolor=SURFACE, linewidth=2)
    for index, value in enumerate(values):
        axis.text(value + 8, index, str(value), va="center", fontsize=8, color=INK)
    axis.set_xlabel("E1 samples", color=MUTED)
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.set_title("E1 cross-model outcomes (same 3,332 samples)", fontsize=10, color=INK, loc="left")
    style(axis)
    figure.tight_layout()
    figure.savefig(output, dpi=180, facecolor=SURFACE)
    figure.savefig(output.with_suffix(".svg"), facecolor=SURFACE)
    plt.close(figure)


def main() -> None:
    rows = read_csv(ROOT / "results" / "summary" / "e3_group_metrics.csv")
    structure_plot(rows, "E1", "merged", OUT / "e3_e1_structure.png", "E1 structure tags (merged test14/16/19; multi-label)")
    length_plot(rows, "E1", "merged", OUT / "e3_e1_length.png", "E1 train-tertile length groups")
    structure_plot(rows, "E2", "photo_test", OUT / "e3_e2_structure.png", "E2 structure tags (photo_test; multi-label)")
    length_plot(rows, "E2", "photo_test", OUT / "e3_e2_length.png", "E2 train-tertile length groups")
    error_plot(OUT / "e3_error_types.png")
    cross_plot(OUT / "e3_cross_model.png")
    print("wrote E3 figures")


if __name__ == "__main__":
    main()
