#!/usr/bin/env python3
"""Create vector figures for the CogniVerse technical report from frozen results.

All plotted values come from files under ``results/`` and ``checkpoints/`` (or
frozen manifests).  The script performs no inference and does not modify any
experiment artifact.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.patches import Patch
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "report" / "latex" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "src"))

# Okabe-Ito colour-blind-safe palette, fixed by model throughout the report.
COLORS = {"M1": "#0072B2", "M2": "#D55E00", "M3": "#009E73"}
LABELS = {"M1": "M1 BTTR", "M2": "M2 零样本", "M3": "M3 LoRA"}
NEUTRAL = "#4D4D4D"
GRID = "#D9DDE3"
MODEL_KEYS = {"M1": "bttr", "M2": "qwen3vl_zero", "M3": "qwen3vl_lora"}

import os
_FONT_CANDIDATES = [
    Path(os.environ["REPORT_FONT"]) if os.environ.get("REPORT_FONT") else None,
    Path.home() / ".fonts" / "NotoSansSC-Regular.otf",
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
]
FONT_PATH = next((path for path in _FONT_CANDIDATES if path and path.is_file()), None)
if FONT_PATH is not None:
    fm.fontManager.addfont(str(FONT_PATH))
    CN_FONT = fm.FontProperties(fname=str(FONT_PATH)).get_name()
else:
    CN_FONT = "DejaVu Sans"

plt.rcParams.update(
    {
        "font.family": CN_FONT,
        "axes.unicode_minus": False,
        "font.size": 8.5,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9.2,
        "xtick.labelsize": 7.8,
        "ytick.labelsize": 7.8,
        "legend.fontsize": 7.8,
        "axes.edgecolor": "#4D4D4D",
        "axes.linewidth": 0.6,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.04,
    }
)


def save(fig, stem: str) -> None:
    fig.savefig(OUT / f"{stem}.pdf")
    fig.savefig(OUT / f"{stem}.png", dpi=300)
    plt.close(fig)


def style_axes(ax, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis=grid_axis, alpha=0.55, zorder=0)
    ax.set_axisbelow(True)


def load_json(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def pct(value: float, digits: int = 2) -> str:
    return f"{value * 100:.{digits}f}%"


def make_main_results() -> None:
    e1 = load_json("results/summary/bootstrap.json")["pooled"]
    e2 = {r["model"]: r for r in load_json("results/summary/e2_photo_test_results.json")["overall"]}
    e2b = {r["model"]: r for r in load_json("results/summary/e2b_photo_test_210_results.json")["overall"]}
    values = {
        "M1": [e1["bttr"]["norm_em"], e2["bttr"]["norm_em"], e2b["bttr"]["norm_em"]],
        "M2": [e1["qwen3vl_zero"]["norm_em"], e2["qwen3vl_zero"]["norm_em"], e2b["qwen3vl_zero"]["norm_em"]],
        "M3": [e1["qwen3vl_lora"]["norm_em"], e2["qwen3vl_lora"]["norm_em"], e2b["qwen3vl_lora"]["norm_em"]],
    }
    datasets = ["E1 官方测试\n(n=3,332)", "E2 受控实拍\n(n=490)", "E2-B 不相交实拍\n(n=210)"]
    fig, ax = plt.subplots(figsize=(6.7, 3.0))
    x = range(len(datasets))
    width = 0.24
    for idx, model in enumerate(["M1", "M2", "M3"]):
        xs = [i + (idx - 1) * width for i in x]
        bars = ax.bar(xs, [100 * v for v in values[model]], width,
                      color=COLORS[model], edgecolor="white", linewidth=0.8,
                      label=LABELS[model], zorder=3)
        for bar, value in zip(bars, values[model]):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.1,
                    f"{value * 100:.2f}", ha="center", va="bottom", fontsize=7.2)
    ax.set_xticks(list(x), datasets)
    ax.set_ylabel("Norm-EM（%）")
    ax.set_ylim(0, 100)
    style_axes(ax)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13), frameon=False)
    save(fig, "fig_main_results")


def make_protocol_compare() -> None:
    boot = load_json("results/summary/bootstrap.json")["pooled"]
    sym = {r["model"]: r for r in load_json("results/summary/structural_exp_rate.json")["aggregate"]}
    v2 = load_json("results/summary/report_v2_analysis.json")["protocols"]["e1"]["metrics"]
    metric_names = ["层A Norm-EM\n（严格词法）", "层B 诊断\n（布局/间距放宽）", "SymLG ExpRate\n（官方结构）", "仅结构率\n（忽略符号类）"]
    series = {
        "M1": [boot["bttr"]["norm_em"], v2["bttr"]["layer_b"], sym["bttr"]["official_exp_rate"], sym["bttr"]["structure_rate"]],
        "M2": [boot["qwen3vl_zero"]["norm_em"], v2["qwen3vl_zero"]["layer_b"], sym["qwen3vl_zero"]["official_exp_rate"], sym["qwen3vl_zero"]["structure_rate"]],
        "M3": [boot["qwen3vl_lora"]["norm_em"], v2["qwen3vl_lora"]["layer_b"], sym["qwen3vl_lora"]["official_exp_rate"], sym["qwen3vl_lora"]["structure_rate"]],
    }
    fig, ax = plt.subplots(figsize=(6.9, 3.1))
    x = list(range(len(metric_names)))
    width = 0.24
    for idx, model in enumerate(["M1", "M2", "M3"]):
        xs = [i + (idx - 1) * width for i in x]
        bars = ax.bar(xs, [100 * v for v in series[model]], width,
                      color=COLORS[model], edgecolor="white", linewidth=0.8,
                      label=LABELS[model], zorder=3)
        for bar, value in zip(bars, series[model]):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.0,
                    f"{value * 100:.1f}", ha="center", va="bottom", fontsize=6.9)
    ax.set_xticks(x, metric_names)
    ax.set_ylabel("比例（%）")
    ax.set_ylim(0, 100)
    style_axes(ax)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13), frameon=False)
    save(fig, "fig_protocol_compare")


def load_e1_sample_rows():
    rows = {}
    gold = {}
    for split in ("test2014", "test2016", "test2019"):
        for line in (ROOT / "data" / "manifests" / f"{split}.jsonl").read_text().splitlines():
            row = json.loads(line)
            gold[row["sample_id"]] = row
        for model in MODEL_KEYS.values():
            run = ROOT / "results" / "runs" / f"phase5-e1-{model}-{split}"
            for line in (run / "scored" / "sample_metrics.jsonl").read_text().splitlines():
                row = json.loads(line)
                rows[(model, row["sample_id"])] = row["norm_match"]
    return gold, rows


def make_e1_groups() -> None:
    gold, matches = load_e1_sample_rows()
    tags = ["integral_sum", "subscript", "nested", "superscript", "fraction", "root", "plain"]
    tag_labels = {
        "integral_sum": "求和/积分", "subscript": "下标", "nested": "嵌套",
        "superscript": "上标", "fraction": "分式", "root": "根式", "plain": "基础表达式",
    }
    length_groups = [("短（≤8）", lambda n: n <= 8), ("中（9–19）", lambda n: 9 <= n <= 19), ("长（≥20）", lambda n: n >= 20)]
    fig, axes = plt.subplots(1, 2, figsize=(7.3, 3.35), gridspec_kw={"width_ratios": [1.55, 1.0]})
    for ax, kind in zip(axes, ["tag", "length"]):
        if kind == "tag":
            groups = [(tag_labels[t], [sid for sid, g in gold.items() if t in g.get("tags", [])]) for t in tags]
            ylabels = [f"{name} (n={len(ids)})" for name, ids in groups]
        else:
            groups = [(name, [sid for sid, g in gold.items() if pred(g["token_count"])]) for name, pred in length_groups]
            ylabels = [f"{name} (n={len(ids)})" for name, ids in groups]
        y = list(range(len(groups)))
        h = 0.24
        for idx, model in enumerate(["M1", "M2", "M3"]):
            vals = [100 * sum(matches[(MODEL_KEYS[model], sid)] for sid in ids) / len(ids) for _, ids in groups]
            ys = [i + (idx - 1) * h for i in y]
            ax.barh(ys, vals, height=h, color=COLORS[model], edgecolor="white",
                    linewidth=0.7, label=LABELS[model], zorder=3)
        ax.set_yticks(y, ylabels)
        ax.invert_yaxis()
        ax.set_xlim(0, 100)
        ax.set_xlabel("Norm-EM（%）")
        style_axes(ax, "x")
        ax.set_title("(a) 按公式结构标签（多标签）" if kind == "tag" else "(b) 按 token 长度", loc="left", fontsize=9)
    handles = [Patch(facecolor=COLORS[m], label=LABELS[m]) for m in ("M1", "M2", "M3")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.015))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, "fig_e1_groups")


def make_e5_robustness() -> None:
    d = load_json("results/summary/e5_degradation_results.json")
    conditions = d["condition_order"]
    cn = {
        "clean": "干净", "blur_light": "轻模糊", "blur_heavy": "重模糊",
        "rotate_light": "轻旋转", "rotate_heavy": "重旋转",
        "illumination_light": "轻光照", "illumination_heavy": "重光照",
    }
    def metric(model: str, cond: str) -> float:
        entry = d["models"][model]
        if cond == "clean":
            value = entry["clean"]
        else:
            value = entry["conditions"][cond]["metrics"]
        return value["norm_em"]
    fig, axes = plt.subplots(1, 2, figsize=(7.3, 3.3), gridspec_kw={"width_ratios": [1.25, 1.55]})
    x = list(range(len(conditions)))
    ax = axes[0]
    markers = {"bttr": "o", "qwen3vl_zero": "s", "qwen3vl_lora": "^"}
    for model, key in MODEL_KEYS.items():
        vals = [100 * metric(key, c) for c in conditions]
        ax.plot(x, vals, color=COLORS[model], marker=markers[key], linewidth=1.6,
                markersize=4.0, label=LABELS[model], zorder=3)
    ax.set_xticks(x, [cn[c] for c in conditions], rotation=28, ha="right")
    ax.set_ylabel("Norm-EM（%）")
    ax.set_ylim(0, 75)
    ax.set_title("(a) 各条件下的绝对精度", loc="left", fontsize=9)
    style_axes(ax)
    ax.legend(ncol=1, loc="lower left", frameon=False)

    ax = axes[1]
    delta_conditions = conditions[1:]
    y = list(range(len(delta_conditions)))
    offsets = {"bttr": -0.24, "qwen3vl_zero": 0.0, "qwen3vl_lora": 0.24}
    for model, key in MODEL_KEYS.items():
        deltas, lows, highs = [], [], []
        for cond in delta_conditions:
            entry = d["models"][key]["conditions"][cond]["delta_vs_clean"]
            delta = entry["delta"]
            deltas.append(100 * delta)
            lows.append(100 * (delta - entry["ci95_low"]))
            highs.append(100 * (entry["ci95_high"] - delta))
        ys = [i + offsets[key] for i in y]
        ax.errorbar(deltas, ys, xerr=[lows, highs], fmt=markers[key], color=COLORS[model],
                    markersize=4.0, elinewidth=1.0, capsize=2.0, label=LABELS[model], zorder=3)
    ax.axvline(0, color=NEUTRAL, linewidth=0.8, linestyle="--", zorder=1)
    ax.set_yticks(y, [cn[c] for c in delta_conditions])
    ax.invert_yaxis()
    ax.set_xlabel("相对 clean 的 Norm-EM 变化（百分点）")
    ax.set_title("(b) 配对差值与 95% 置信区间", loc="left", fontsize=9)
    style_axes(ax, "x")
    ax.set_xlim(-32, 9)
    fig.tight_layout()
    save(fig, "fig_e5_robustness")


def structural_tokens(tokens):
    return tuple(sorted(t for t in tokens if t in {r"\frac", r"\sqrt", r"\sum", r"\int", r"\lim", r"\prod", "^", "_"}))


def make_lora_transition() -> None:
    from cogniverse.common.latex import analyze_latex

    gold = {}
    for split in ("test2014", "test2016", "test2019"):
        for line in (ROOT / "data" / "manifests" / f"{split}.jsonl").read_text().splitlines():
            row = json.loads(line)
            gold[row["sample_id"]] = row
    preds, scores = {}, {}
    for model in ("qwen3vl_zero", "qwen3vl_lora"):
        for split in ("test2014", "test2016", "test2019"):
            run = ROOT / "results" / "runs" / f"phase5-e1-{model}-{split}"
            for line in (run / "predictions.jsonl").read_text().splitlines():
                row = json.loads(line)
                preds[(model, row["sample_id"])] = row
            for line in (run / "scored" / "sample_metrics.jsonl").read_text().splitlines():
                row = json.loads(line)
                scores[(model, row["sample_id"])] = row["norm_match"]
    symlg = {}
    with (ROOT / "results" / "summary" / "structural_exp_rate_samples.csv").open() as fh:
        for row in csv.DictReader(fh):
            if row["model"] == "qwen3vl_zero":
                symlg[row["sample_id"]] = bool(int(row["official_correct"])) if row["evaluated"] == "1" else False
    aliases = {
        r"\to": r"\rightarrow", r"\le": r"\leq", r"\ge": r"\geq",
        r"\ne": r"\neq", r"\lt": "<", r"\gt": ">",
    }
    drop = {
        r"\left", r"\right", r"\limits", r"\,", r"\;", r"\!",
        r"\quad", r"\qquad", r"\ ", r"\displaystyle",
    }

    def layer_b_tokens(tokens):
        result = [aliases.get(t, t) for t in tokens if t not in drop]
        changed = True
        while changed:
            changed = False
            compacted = []
            i = 0
            while i < len(result):
                if (i + 2 < len(result) and result[i] == "{" and result[i + 1] not in {"{", "}"}
                        and result[i + 2] == "}"):
                    compacted.append(result[i + 1])
                    i += 3
                    changed = True
                else:
                    compacted.append(result[i])
                    i += 1
            result = compacted
        return tuple(result)

    def layer_b_match(sid: str) -> bool:
        mid = "qwen3vl_zero"
        pred = analyze_latex(preds[(mid, sid)]["latex_pred"]).tokens
        target = analyze_latex(gold[sid]["latex_target"]).tokens
        return layer_b_tokens(pred) == layer_b_tokens(target)

    transitions = Counter()
    fixed_cats = Counter()
    for sid in gold:
        a = scores[("qwen3vl_zero", sid)]
        b = scores[("qwen3vl_lora", sid)]
        if a and b:
            transitions["both"] += 1
        elif not a and b:
            transitions["fixed"] += 1
            if layer_b_match(sid):
                fixed_cats["format"] += 1
            elif symlg[sid]:
                fixed_cats["notation"] += 1
            else:
                p_tokens = analyze_latex(preds[("qwen3vl_zero", sid)]["latex_pred"]).tokens
                g_tokens = analyze_latex(gold[sid]["latex_target"]).tokens
                fixed_cats["same_struct" if structural_tokens(p_tokens) == structural_tokens(g_tokens) else "changed_struct"] += 1
        elif a and not b:
            transitions["broken"] += 1
        else:
            transitions["both_wrong"] += 1

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.15), gridspec_kw={"width_ratios": [1.0, 1.3]})
    ax = axes[0]
    matrix = [[transitions["both"], transitions["broken"]],
              [transitions["fixed"], transitions["both_wrong"]]]
    shades = [["#D8E8F3", "#F3D9CB"], ["#D4EDE3", "#E6E6E6"]]
    for i in range(2):
        for j in range(2):
            ax.add_patch(plt.Rectangle((j, 1 - i), 1, 1, facecolor=shades[i][j],
                                       edgecolor="white", linewidth=2.0, zorder=2))
            ax.text(j + 0.5, 1 - i + 0.56, f"{matrix[i][j]:,}", ha="center", va="center",
                    fontsize=13, fontweight="bold", color="#1F2933", zorder=3)
            ax.text(j + 0.5, 1 - i + 0.23, f"{100 * matrix[i][j] / len(gold):.1f}%", ha="center",
                    va="center", fontsize=8.5, color="#3D4852", zorder=3)
    ax.set_xlim(0, 2)
    ax.set_ylim(0, 2)
    ax.set_xticks([0.5, 1.5], ["M3 正确", "M3 错误"])
    ax.set_yticks([1.5, 0.5], ["M2 正确", "M2 错误"])
    ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=5)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xlabel("净增加：534 − 206 = 328 条（+9.84 pp）", labelpad=10, fontsize=8.5)
    ax.set_title("(a) 层 A Norm-EM 的 2×2 正确性转移", loc="left", fontsize=9, pad=26)

    ax = axes[1]
    total_fixed = transitions["fixed"]
    format_n = fixed_cats["format"] + fixed_cats["notation"]
    parts = [
        ("层 B / SymLG 下等价差异", format_n, "#6C8EBF"),
        ("结构命令多重集不变", fixed_cats["same_struct"], "#82B366"),
        ("结构命令多重集变化", fixed_cats["changed_struct"], "#D6B656"),
    ]
    left = 0
    for label, value, color in parts:
        ax.barh([0], [value], left=left, color=color, edgecolor="white", height=0.46, zorder=3)
        ax.text(left + value / 2, 0, f"{value}", ha="center", va="center", color="white",
                fontsize=9.0, fontweight="bold")
        left += value
    ax.set_xlim(0, total_fixed)
    ax.set_yticks([0], [f"M3 修正的 {total_fixed} 条"])
    ax.set_xlabel("样本数")
    ax.set_title("(b) 修正样本的差异类型（描述性分类）", loc="left", fontsize=9)
    style_axes(ax, "x")
    legend_handles = [Patch(facecolor=c, label=f"{l} ({v})") for l, v, c in parts]
    ax.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.48, -0.30),
              ncol=1, frameon=False, fontsize=7.4)
    fig.tight_layout()
    save(fig, "fig_lora_transition")

def make_bttr_training() -> None:
    summary = load_json("checkpoints/bttr/phase2-main-seed42/summary.json")
    epochs = [e["epoch"] for e in summary["epoch_metrics"]]
    train_loss = [e["train_loss"] for e in summary["epoch_metrics"]]
    val_loss = [e["val_loss"] for e in summary["epoch_metrics"]]
    val_em = [100 * e["val_norm_em"] for e in summary["epoch_metrics"]]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8))
    ax = axes[0]
    ax.plot(epochs, train_loss, color="#0072B2", marker="o", markersize=3.2, linewidth=1.3, label="训练损失")
    ax.plot(epochs, val_loss, color="#D55E00", marker="s", markersize=3.2, linewidth=1.3, label="验证损失")
    ax.set_xlabel("Epoch")
    ax.set_ylabel("交叉熵损失")
    ax.set_xticks([1, 5, 9, 13, 17, 21, 25, 29])
    ax.set_title("(a) 训练/验证损失", loc="left", fontsize=9)
    style_axes(ax)
    ax.legend(frameon=False, loc="upper right")

    ax = axes[1]
    ax.plot(epochs, val_em, color="#009E73", marker="^", markersize=3.5, linewidth=1.4)
    best_i = max(range(len(val_em)), key=lambda i: val_em[i])
    ax.scatter([epochs[best_i]], [val_em[best_i]], s=38, color="#D55E00", zorder=4)
    ax.annotate(f"best epoch {epochs[best_i]}: {val_em[best_i]:.2f}%",
                xy=(epochs[best_i], val_em[best_i]), xytext=(2.2, 52),
                arrowprops={"arrowstyle": "->", "lw": 0.7, "color": NEUTRAL}, fontsize=7.4)
    ax.set_xlabel("Epoch")
    ax.set_ylabel("内部验证 Norm-EM（%）")
    ax.set_ylim(0, 78)
    ax.set_xticks([1, 5, 9, 13, 17, 21, 25, 29])
    ax.set_title("(b) 内部验证选模指标（beam 3 / max_len 120）", loc="left", fontsize=9)
    style_axes(ax)
    fig.tight_layout()
    save(fig, "fig_bttr_training")


def make_e5_examples() -> None:
    condition_order = ["clean", "blur_light", "blur_heavy", "rotate_light", "rotate_heavy", "illumination_light", "illumination_heavy"]
    labels = ["干净", "轻模糊", "重模糊", "轻旋转", "重旋转", "轻光照", "重光照"]
    rows = [
        ("crohme_test2019_ISICal19_1201_em_754", "嵌套根式公式"),
        ("crohme_test2019_ISICal19_1201_em_759", "积分/下标公式"),
    ]
    font_path = str(FONT_PATH) if FONT_PATH is not None else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font = ImageFont.truetype(font_path, 22)
    small = ImageFont.truetype(font_path, 17)
    cell_w, cell_h, gap, margin = 170, 92, 6, 10
    width = margin * 2 + len(condition_order) * cell_w + (len(condition_order) - 1) * gap
    row_h = cell_h + 30
    height = margin * 2 + 30 + len(rows) * row_h
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    for col, label in enumerate(labels):
        x = margin + col * (cell_w + gap)
        draw.text((x + cell_w / 2, margin + 8), label, fill="#1F2933", font=font, anchor="ma")
    for ridx, (sid, gold) in enumerate(rows):
        y0 = margin + 36 + ridx * row_h
        for col, cond in enumerate(condition_order):
            path = ROOT / "data" / "e5" / cond / "images" / f"{sid}.png"
            with Image.open(path) as opened:
                image = opened.convert("L")
            x = margin + col * (cell_w + gap)
            draw.rectangle([x, y0, x + cell_w, y0 + cell_h], outline="#C9CED6", fill="#FFFFFF")
            preview = image.copy()
            preview.thumbnail((cell_w - 12, cell_h - 12), Image.Resampling.LANCZOS)
            sheet.paste(preview.convert("RGB"),
                        (x + (cell_w - preview.width) // 2, y0 + (cell_h - preview.height) // 2))
        draw.text((margin, y0 + cell_h + 4), f"{gold}    {sid}", fill="#4D4D4D", font=small)
    sheet.save(OUT / "fig_e5_examples.png")



def make_cases() -> None:
    # All records are frozen raw outputs: (title, note, sample_id, manifest,
    # run_template, image_path).  The trivial E1 success case is omitted to keep
    # the figure readable; delimiter/alias handling is noted in case 1.
    cases = [
        ("E1 格式差异案例", "M2 仅因 y_n 与 y_{n} 分组差异失败；右箭头别名及外层 $ 已由规范化处理",
         "crohme_test2014_RIT_2014_200", "data/manifests/test2014.jsonl",
         "results/runs/phase5-e1-{model}-test2014",
         "data/processed/images/test2014/crohme_test2014_RIT_2014_200.png"),
        ("E1 微调后退化案例", "M2 正确；M3 将 α 写为 a，属于真实内容错误",
         "crohme_test2019_UN19_1043_em_623", "data/manifests/test2019.jsonl",
         "results/runs/phase5-e1-{model}-test2019",
         "data/processed/images/test2019/crohme_test2019_UN19_1043_em_623.png"),
        ("E1 BTTR 独有正确案例", "M1 正确；两个 VLM 均出现符号/结构错误",
         "crohme_test2019_UN19_1036_em_520", "data/manifests/test2019.jsonl",
         "results/runs/phase5-e1-{model}-test2019",
         "data/processed/images/test2019/crohme_test2019_UN19_1036_em_520.png"),
        ("E2 受控实拍案例", "M3 正确；M2 将 -f√M 误识别为含分式的表达式",
         "photo_test_0065", "data/manifests/photo_test.jsonl",
         "results/runs/phase5-e2-{model}-photo_test",
         "data/processed/images/photo_test/photo_test_0065.png"),
        ("E2-B 实拍案例", "BTTR 正确；M2 仅格式差异，M3 将 x 写为 X",
         "photo_test_210_0081", "data/photo_test/testonly_210/data_root/manifests/photo_test.jsonl",
         "results/runs/phase5-e2b-{model}-photo_test_210",
         "data/photo_test/testonly_210/data_root/processed/images/photo_test/photo_test_210_0081.png"),
    ]
    font_path = str(FONT_PATH) if FONT_PATH is not None else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font_cn = ImageFont.truetype(font_path, 25)
    font_note = ImageFont.truetype(font_path, 20)
    font_mono = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
    width, margin, row_h = 1420, 14, 198
    height = margin * 2 + len(cases) * row_h
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    import textwrap
    for idx, (title, note, sid, manifest_path, run_template, image_path) in enumerate(cases):
        y = margin + idx * row_h
        draw.rectangle([margin, y, width - margin, y + row_h - 8], outline="#D5DAE1", fill="#FCFCFD")
        gold_row = None
        for line in (ROOT / manifest_path).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["sample_id"] == sid:
                gold_row = row
                break
        if gold_row is None:
            raise KeyError(sid)
        preds = {}
        for model, key in MODEL_KEYS.items():
            run = ROOT / run_template.format(model=key)
            for line in (run / "predictions.jsonl").read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["sample_id"] == sid:
                    preds[model] = row["raw_output"]
                    break
        with Image.open(ROOT / image_path) as opened:
            img = opened.convert("L")
        box_w, box_h = 270, 120
        scale = min((box_w - 16) / img.width, (box_h - 12) / img.height)
        if scale > 1:
            img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                             Image.Resampling.LANCZOS)
        else:
            img.thumbnail((box_w - 16, box_h - 12), Image.Resampling.LANCZOS)
        draw.rectangle([margin + 8, y + 16, margin + 8 + box_w, y + 16 + box_h],
                       outline="#E1E5EA", fill="white")
        sheet.paste(img.convert("RGB"),
                    (margin + 8 + (box_w - img.width) // 2, y + 16 + (box_h - img.height) // 2))
        x = margin + 8 + box_w + 18
        draw.text((x, y + 8), f"{idx + 1}. {title}  ({sid})", fill="#1F2933", font=font_cn)
        draw.text((x, y + 40), note, fill="#606B78", font=font_note)
        lines = [("Gold", gold_row["latex_target"])]
        for model in ("M1", "M2", "M3"):
            lines.append((LABELS[model], preds[model]))
        yy = y + 68
        max_width_chars = 74
        for label, text in lines:
            draw.text((x, yy), f"{label}:", fill="#17416B", font=font_cn)
            wrapped = textwrap.wrap(text, width=max_width_chars) or [""]
            for j, part in enumerate(wrapped[:2]):
                draw.text((x + 155, yy + j * 23), part, fill="#2F343B", font=font_mono)
            yy += 23 * min(2, max(1, len(wrapped))) + 1
    sheet.save(OUT / "fig_cases.png")


def make_e4_results() -> None:
    path = ROOT / "results/summary/e4_25_results.json"
    if not path.is_file():
        print("skip fig_e4_results: results/summary/e4_25_results.json missing")
        return
    d = load_json("results/summary/e4_25_results.json")
    datasets = [
        ("e1", "E1 官方测试\n(n=3,332)"),
        ("e2", "E2 受控实拍\n(n=490)"),
        ("e2b", "E2-B 不相交实拍\n(n=210)"),
    ]
    colors = {"M2": COLORS["M2"], "M3": COLORS["M3"], "E4-25": "#CC79A7"}
    labels = {"M2": "M2 零样本", "M3": "M3 LoRA", "E4-25": "E4-25（25% 数据）"}
    keys = {"M2": "qwen3vl_zero", "M3": "qwen3vl_lora", "E4-25": "e4"}
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.15),
                             gridspec_kw={"width_ratios": [1.3, 1.0]})
    ax = axes[0]
    x = list(range(len(datasets)))
    width = 0.25
    for idx, model in enumerate(("M2", "M3", "E4-25")):
        vals = [100 * d["comparisons_selected"][kind]["metrics"][keys[model]]["layer_a"]
                for kind, _ in datasets]
        xs = [i + (idx - 1) * width for i in x]
        bars = ax.bar(xs, vals, width, color=colors[model], edgecolor="white",
                      linewidth=0.8, label=labels[model], zorder=3)
        for bar, value in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.8,
                    f"{value:.2f}", ha="center", va="bottom", fontsize=6.8)
    ax.set_xticks(x, [label for _, label in datasets])
    ax.set_ylabel("层 A Norm-EM（%）")
    ax.set_ylim(0, 115)
    style_axes(ax)
    ax.set_title("(a) E4-25 与参考模型（选中 epoch3）", loc="left", fontsize=8.8)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 0.99),
              frameon=False, fontsize=6.4, handlelength=1.1, columnspacing=0.9)

    ax = axes[1]
    epochs = [1, 2, 3]
    series = [
        ("val884", [100 * d["val884_recheck"]["epochs"][f"epoch{e}"]["official_layer_a_norm_em"]
                    for e in epochs], NEUTRAL, "o", "--"),
        ("E1", [100 * d["epoch_progression"][f"epoch{e}"]["e1"]["layer_a"]
                for e in epochs], "#0072B2", "s", "-"),
        ("E2 490", [100 * d["epoch_progression"][f"epoch{e}"]["e2"]["layer_a"]
                    for e in epochs], "#D55E00", "^", "-"),
        ("E2-B 210", [100 * d["epoch_progression"][f"epoch{e}"]["e2b"]["layer_a"]
                      for e in epochs], "#009E73", "D", "-"),
    ]
    for name, vals, color, marker, linestyle in series:
        ax.plot(epochs, vals, color=color, marker=marker, markersize=4.0,
                linewidth=1.5, linestyle=linestyle, label=name, zorder=3)
    ax.set_xticks(epochs, [str(e) for e in epochs])
    ax.set_xlabel("epoch")
    ax.set_ylabel("层 A Norm-EM（%）")
    ax.set_ylim(0, 100)
    style_axes(ax)
    ax.set_title("(b) E4-25 三个 epoch 的精度变化", loc="left", fontsize=8.8)
    ax.legend(ncol=2, loc="lower right", frameon=False, fontsize=6.8)
    fig.tight_layout(w_pad=1.6)
    save(fig, "fig_e4_results")

def main() -> None:
    make_main_results()
    make_protocol_compare()
    make_e1_groups()
    make_e5_robustness()
    make_lora_transition()
    make_bttr_training()
    make_e5_examples()
    make_cases()
    make_e4_results()
    print(f"wrote report figures to {OUT}")


if __name__ == "__main__":
    main()
