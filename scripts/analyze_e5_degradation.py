#!/usr/bin/env python3
"""Summarize the frozen E5 degradation runs with paired, sample-level deltas.

All numbers come from each run's ``scored/`` artifacts.  Conditions share the
same 200 source formulas, so every condition is compared with clean using a
paired bootstrap over sample_id (not treated as an independent sample size).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from cogniverse.common.files import read_jsonl, write_json
from cogniverse.common.latex import analyze_latex
from cogniverse.data.degrade import CONDITION_ORDER, CONDITIONS

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
OUT = ROOT / "results" / "summary"
REPORTS = ROOT / "reports" / "phase5"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
LABELS = {
    "bttr": "M1 BTTR",
    "qwen3vl_zero": "M2 Qwen zero-shot",
    "qwen3vl_lora": "M3 Qwen LoRA",
}
PRIMARY_ORDER = (
    "integral_sum",
    "root",
    "fraction",
    "superscript",
    "subscript",
    "plain",
)
SHORT = {
    "clean": "clean",
    "blur_light": "blur-L",
    "blur_heavy": "blur-H",
    "rotate_light": "rot-L",
    "rotate_heavy": "rot-H",
    "illumination_light": "illum-L",
    "illumination_heavy": "illum-H",
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def primary(tags: list[str]) -> str:
    for tag in PRIMARY_ORDER:
        if tag in tags:
            return tag
    return "plain"


def load_run(model: str, condition: str) -> dict | None:
    run = RUNS / f"phase5-e5-{model}-{condition}"
    paths = {
        "metrics": run / "scored" / "metrics.json",
        "samples": run / "scored" / "sample_metrics.jsonl",
        "predictions": run / "predictions.jsonl",
    }
    if not all(path.is_file() for path in paths.values()):
        return None
    metrics = read_json(paths["metrics"])
    samples = {row["sample_id"]: row for row in read_jsonl(paths["samples"])}
    predictions = {
        row["sample_id"]: row for row in read_jsonl(paths["predictions"])
    }
    return {
        "run_id": run.name,
        "metrics": metrics,
        "samples": samples,
        "predictions": predictions,
    }


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> list[float]:
    """Wilson score interval for one proportion."""
    if total <= 0:
        return [0.0, 0.0]
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = (
        z
        * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
        / denominator
    )
    return [float(max(0.0, centre - half)), float(min(1.0, centre + half))]


def paired_bootstrap(
    ids: list[str],
    clean: dict[str, dict],
    condition: dict[str, dict],
    *,
    field: str = "norm_match",
    resamples: int = 5000,
    seed: int = 20261212,
) -> dict:
    rng = np.random.default_rng(seed)
    deltas = np.array(
        [
            float(bool(condition[sid][field])) - float(bool(clean[sid][field]))
            for sid in ids
        ],
        dtype=np.float64,
    )
    draws = np.empty(resamples, dtype=np.float64)
    for index in range(resamples):
        picks = rng.integers(0, len(ids), len(ids))
        draws[index] = deltas[picks].mean()
    low, median, high = np.percentile(draws, [2.5, 50, 97.5])
    return {
        "delta": float(deltas.mean()),
        "ci95_low": float(low),
        "ci95_median": float(median),
        "ci95_high": float(high),
        "resamples": resamples,
        "seed": seed,
        "cluster": "sample_id",
    }


def load_adapter_labels() -> set[str] | None:
    path = ROOT.parent / "cv_bundle" / "manifests" / "train.jsonl.gz"
    if not path.is_file():
        return None
    labels: set[str] = set()
    with gzip.open(path, "rt", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                labels.add(analyze_latex(json.loads(line)["gt"]).latex)
    return labels


def summarize_model(
    model: str,
    selected: list[dict],
    adapter_labels: set[str] | None,
) -> dict | None:
    clean_run = load_run(model, "clean")
    if clean_run is None:
        return None
    ids = [row["sample_id"] for row in selected]
    clean_samples = clean_run["samples"]
    if set(ids) - clean_samples.keys():
        raise SystemExit(f"{model}: clean run does not cover the E5 selection")
    structure = {row["sample_id"]: primary(row["tags"]) for row in selected}
    seen = (
        {row["sample_id"]: row["latex_target"] in adapter_labels for row in selected}
        if adapter_labels is not None
        else None
    )
    result = {
        "label": LABELS[model],
        "run_id": clean_run["run_id"],
        "clean": clean_run["metrics"],
        "conditions": {},
        "structure": {},
        "adapter_overlap": {},
    }
    for condition in CONDITION_ORDER:
        run = clean_run if condition == "clean" else load_run(model, condition)
        if run is None:
            continue
        if set(run["samples"]) != set(ids):
            raise SystemExit(f"{model}/{condition}: coverage differs from selection")
        metrics = run["metrics"]
        clean_correct = [
            sid for sid in ids if bool(clean_samples[sid]["norm_match"])
        ]
        clean_wrong = [sid for sid in ids if not bool(clean_samples[sid]["norm_match"])]
        degraded_wrong = [
            sid for sid in clean_correct if not bool(run["samples"][sid]["norm_match"])
        ]
        rescued = [
            sid for sid in clean_wrong if bool(run["samples"][sid]["norm_match"])
        ]
        entry = {
            "run_id": run["run_id"],
            "metrics": metrics,
            "norm_em_ci95": wilson_ci(
                sum(bool(row["norm_match"]) for row in run["samples"].values()),
                len(run["samples"]),
            ),
            "delta_vs_clean": paired_bootstrap(ids, clean_samples, run["samples"]),
            "conditional": {
                "clean_correct_n": len(clean_correct),
                "clean_correct_degraded_wrong": len(degraded_wrong),
                "clean_correct_degraded_wrong_rate": (
                    len(degraded_wrong) / len(clean_correct) if clean_correct else 0.0
                ),
                "clean_wrong_n": len(clean_wrong),
                "clean_wrong_rescued": len(rescued),
                "clean_wrong_rescued_rate": (
                    len(rescued) / len(clean_wrong) if clean_wrong else 0.0
                ),
            },
            "discordant": {
                "clean_correct_condition_wrong": sum(
                    bool(clean_samples[sid]["norm_match"])
                    and not bool(run["samples"][sid]["norm_match"])
                    for sid in ids
                ),
                "clean_wrong_condition_correct": sum(
                    not bool(clean_samples[sid]["norm_match"])
                    and bool(run["samples"][sid]["norm_match"])
                    for sid in ids
                ),
            },
            "failure_codes": metrics.get("failure_codes", {}),
        }
        clean_norm = clean_run["metrics"]["norm_em"]
        entry["retention"] = (
            float(entry["metrics"]["norm_em"]) / float(clean_norm)
            if condition != "clean" and clean_norm
            else 1.0
        )
        if seen is not None:
            for group_name, wanted in (("seen_in_adapter_train", True), ("unseen", False)):
                group_ids = [sid for sid in ids if seen[sid] is wanted]
                if not group_ids:
                    continue
                entry.setdefault("adapter_overlap", {})[group_name] = {
                    "n": len(group_ids),
                    "norm_em": mean(
                        bool(run["samples"][sid]["norm_match"]) for sid in group_ids
                    ),
                    "clean_norm_em": mean(
                        bool(clean_samples[sid]["norm_match"]) for sid in group_ids
                    ),
                }
        result["conditions"][condition] = entry

    for family in PRIMARY_ORDER:
        family_ids = [sid for sid in ids if structure[sid] == family]
        if not family_ids:
            continue
        family_entry = {
            "n": len(family_ids),
            "clean_norm_em": mean(
                bool(clean_samples[sid]["norm_match"]) for sid in family_ids
            ),
            "conditions": {},
        }
        for condition in CONDITION_ORDER:
            run = clean_run if condition == "clean" else load_run(model, condition)
            if run is None:
                continue
            family_entry["conditions"][condition] = {
                "norm_em": mean(
                    bool(run["samples"][sid]["norm_match"]) for sid in family_ids
                ),
                "delta_vs_clean": mean(
                    bool(run["samples"][sid]["norm_match"])
                    - bool(clean_samples[sid]["norm_match"])
                    for sid in family_ids
                ),
            }
        result["structure"][family] = family_entry
    if seen is not None:
        result["adapter_overlap"] = {
            "seen_count": sum(seen.values()),
            "unseen_count": sum(not value for value in seen.values()),
            "total": len(seen),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-json", type=Path, default=OUT / "e5_degradation_results.json")
    parser.add_argument("--out-csv", type=Path, default=OUT / "e5_degradation_results.csv")
    parser.add_argument("--out-md", type=Path, default=REPORTS / "e5_degradation_summary.md")
    args = parser.parse_args()
    selected = read_jsonl(ROOT / "data" / "e5" / "selected.jsonl")
    selection = read_json(ROOT / "data" / "e5" / "selection.json")
    adapter_labels = load_adapter_labels()
    models = {}
    for model in MODELS:
        summary = summarize_model(model, selected, adapter_labels)
        if summary is None:
            print(f"[skip] {model}: clean or condition artifacts missing")
            continue
        models[model] = summary

    output = {
        "experiment": "E5",
        "source_split": "test2019",
        "n_sources": len(selected),
        "conditions": {key: CONDITIONS[key] for key in CONDITION_ORDER},
        "condition_order": list(CONDITION_ORDER),
        "selection": selection,
        "models": models,
        "adapter_training_labels_available": adapter_labels is not None,
        "analysis": {
            "delta_definition": "condition Norm-EM minus clean Norm-EM on the same sample IDs",
            "bootstrap": "paired sample_id bootstrap, 5000 resamples, seed 20261212",
            "independent_n": False,
            "note": "Degraded copies are repeated measures of 200 sources, not 1400 independent samples.",
        },
    }
    write_json(args.out_json, output)

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "model",
        "model_label",
        "condition",
        "n",
        "norm_em",
        "raw_em",
        "ser",
        "ned",
        "render_rate",
        "failure_rate",
        "p50_ms",
        "p95_ms",
        "delta_norm_em",
        "delta_ci95_low",
        "delta_ci95_high",
        "delta_ser",
        "delta_ned",
        "delta_failure_rate",
        "retention",
        "clean_correct_condition_wrong",
        "clean_wrong_condition_correct",
        "clean_correct_n",
        "clean_correct_degraded_wrong_rate",
        "clean_wrong_n",
        "clean_wrong_rescued_rate",
    ]
    rows = []
    for model, model_result in models.items():
        clean = model_result["conditions"]["clean"]["metrics"]
        for condition, entry in model_result["conditions"].items():
            metrics = entry["metrics"]
            delta = entry["delta_vs_clean"]
            rows.append(
                {
                    "model": model,
                    "model_label": model_result["label"],
                    "condition": condition,
                    "n": metrics["samples"],
                    "norm_em": metrics["norm_em"],
                    "raw_em": metrics["raw_em"],
                    "ser": metrics["ser"],
                    "ned": metrics["ned"],
                    "render_rate": metrics["render_rate"],
                    "failure_rate": metrics["failure_rate"],
                    "p50_ms": metrics["p50_ms"],
                    "p95_ms": metrics["p95_ms"],
                    "delta_norm_em": delta["delta"],
                    "delta_ci95_low": delta["ci95_low"],
                    "delta_ci95_high": delta["ci95_high"],
                    "delta_ser": metrics["ser"] - clean["ser"],
                    "delta_ned": metrics["ned"] - clean["ned"],
                    "delta_failure_rate": metrics["failure_rate"] - clean["failure_rate"],
                    "retention": entry["retention"],
                    "clean_correct_condition_wrong": entry["discordant"][
                        "clean_correct_condition_wrong"
                    ],
                    "clean_wrong_condition_correct": entry["discordant"][
                        "clean_wrong_condition_correct"
                    ],
                    "clean_correct_n": entry["conditional"]["clean_correct_n"],
                    "clean_correct_degraded_wrong_rate": entry["conditional"][
                        "clean_correct_degraded_wrong_rate"
                    ],
                    "clean_wrong_n": entry["conditional"]["clean_wrong_n"],
                    "clean_wrong_rescued_rate": entry["conditional"][
                        "clean_wrong_rescued_rate"
                    ],
                }
            )
    with args.out_csv.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# E5 synthetic degradation: paired summary",
        "",
        "Same 200 test2019 source formulas; each condition is a repeated measure.",
        "Delta = condition Norm-EM − clean Norm-EM (percentage points).",
        "",
        "| Model | Condition | Norm-EM | Δ pp | 95% CI | SER | Failure | Worsened/improved |",
        "| --- | --- | ---: | ---: | --- | ---: | ---: | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['model_label']} | {SHORT[row['condition']]} | "
            f"{100 * row['norm_em']:.2f}% | {100 * row['delta_norm_em']:+.2f} | "
            f"[{100 * row['delta_ci95_low']:+.1f}, {100 * row['delta_ci95_high']:+.1f}] | "
            f"{row['ser']:.4f} | {100 * row['failure_rate']:.1f}% | "
            f"{row['clean_correct_condition_wrong']}/{row['clean_wrong_condition_correct']} |"
        )
    lines.append("")
    lines.append(
        "Adapter overlap: "
        + ", ".join(
            f"{key}={value['adapter_overlap']['seen_count']}/{value['adapter_overlap']['total']}"
            for key, value in models.items()
            if key == "qwen3vl_lora" and "seen_count" in value.get("adapter_overlap", {})
        )
    )
    args.out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    table_lines = [
        "# E5 degradation tables",
        "",
        "## Condition x model (Norm-EM, delta vs clean in pp)",
        "",
        "| Condition | "
        + " | ".join(f"{models[key]['label']} | Δ" for key in MODELS if key in models)
        + " |",
        "| --- | " + " | ".join("---: | ---:" for _ in MODELS if _ in models) + " |",
    ]
    for condition in CONDITION_ORDER:
        cells = []
        for model in MODELS:
            if model not in models or condition not in models[model]["conditions"]:
                continue
            entry = models[model]["conditions"][condition]
            cells.append(f"{100 * entry['metrics']['norm_em']:.2f}%")
            cells.append(f"{100 * entry['delta_vs_clean']['delta']:+.2f}")
        table_lines.append(f"| {SHORT[condition]} | " + " | ".join(cells) + " |")
    table_lines += [
        "",
        "## Paired deltas with 95% CI",
        "",
        "| Model | Condition | Δ Norm-EM (pp) | 95% CI | Retention | SER | Failure | Clean-correct → wrong |",
        "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for model, model_result in models.items():
        for condition, entry in model_result["conditions"].items():
            delta = entry["delta_vs_clean"]
            conditional = entry["conditional"]
            table_lines.append(
                f"| {model_result['label']} | {SHORT[condition]} | "
                f"{100 * delta['delta']:+.2f} | "
                f"[{100 * delta['ci95_low']:+.1f}, {100 * delta['ci95_high']:+.1f}] | "
                f"{100 * entry['retention']:.1f}% | "
                f"{entry['metrics']['ser']:.4f} | "
                f"{100 * entry['metrics']['failure_rate']:.1f}% | "
                f"{conditional['clean_correct_degraded_wrong']}/"
                f"{conditional['clean_correct_n']} "
                f"({100 * conditional['clean_correct_degraded_wrong_rate']:.1f}%) |"
            )
    table_lines += [
        "",
        "## Mean degradation drop by primary structure",
        "",
        "| Structure | N | "
        + " | ".join(f"{models[key]['label']} clean | Δ" for key in MODELS if key in models)
        + " |",
        "| --- | ---: | " + " | ".join("---: | ---:" for _ in MODELS if _ in models) + " |",
    ]
    for family in PRIMARY_ORDER:
        counts = [
            models[model]["structure"].get(family, {}).get("n")
            for model in MODELS
            if model in models
        ]
        count = next((value for value in counts if value), 0)
        cells = []
        for model in MODELS:
            if model not in models:
                continue
            entry = models[model]["structure"].get(family)
            if entry is None:
                cells += ["—", "—"]
                continue
            degraded = [
                value["delta_vs_clean"]
                for condition, value in entry["conditions"].items()
                if condition != "clean"
            ]
            cells += [
                f"{100 * entry['clean_norm_em']:.1f}%",
                f"{100 * float(np.mean(degraded)):+.1f}" if degraded else "—",
            ]
        table_lines.append(f"| {family} | {count} | " + " | ".join(cells) + " |")
    table_lines += [
        "",
        "## Failure codes",
        "",
        "| Model | Condition | Failure codes |",
        "| --- | --- | --- |",
    ]
    for model, model_result in models.items():
        for condition, entry in model_result["conditions"].items():
            codes = entry.get("failure_codes") or {}
            code_text = ", ".join(f"{key}={value}" for key, value in sorted(codes.items())) or "—"
            table_lines.append(f"| {model_result['label']} | {SHORT[condition]} | {code_text} |")
    (args.out_md.parent / "e5_degradation_tables.md").write_text(
        "\n".join(table_lines) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out_json}, {args.out_csv}, {args.out_md}")


if __name__ == "__main__":
    main()
