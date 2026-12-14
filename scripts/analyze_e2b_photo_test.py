#!/usr/bin/env python3
"""Analyze the 210-photo E2-B supplementary test without changing predictions.

Inputs are the isolated E2-B root and the three frozen runs written by
``run_phase5_e2b.sh``.  The official metric remains strict
``latex-v2-strict`` Norm-EM from the scorer; subgroup, diagnostic and bootstrap
numbers are descriptive additions only.

Usage:
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2b_photo_test.py
"""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
from pathlib import Path
from statistics import mean, median

import numpy as np

from cogniverse.common.latex import analyze_latex

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
OUT = ROOT / "results" / "summary"
REPORTS = ROOT / "reports" / "phase5"
DATA_ROOT = ROOT / "data/photo_test/testonly_210/data_root"
FORMULAS = ROOT / "data/photo_test/testonly_210/formulas.json"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
LABELS = {
    "bttr": "M1 BTTR",
    "qwen3vl_zero": "M2 Qwen zero-shot",
    "qwen3vl_lora": "M3 Qwen LoRA",
}
STRICT_ALIASES = {
    "\\to": "\\rightarrow",
    "\\le": "\\leq",
    "\\ge": "\\geq",
    "\\ne": "\\neq",
    "\\lt": "<",
    "\\gt": ">",
}
FORMAT_DROP = {
    "\\left",
    "\\right",
    "\\limits",
    "\\,",
    "\\;",
    "\\!",
    "\\quad",
    "\\qquad",
    "\\ ",
    "\\displaystyle",
}
LENGTH_BINS = ("<10", "10-14", "15-19", "20-29", "30+")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def collapse_braces(tokens: list[str]) -> tuple[str, ...]:
    depth = 0
    for token in tokens:
        depth += (token == "{") - (token == "}")
        if depth < 0:
            return tuple(tokens)
    if depth:
        return tuple(tokens)
    changed = True
    while changed:
        changed = False
        out: list[str] = []
        index = 0
        while index < len(tokens):
            if (
                tokens[index] == "{"
                and index + 2 < len(tokens)
                and tokens[index + 1] not in {"{", "}"}
                and tokens[index + 2] == "}"
            ):
                out.append(tokens[index + 1])
                index += 3
                changed = True
            else:
                out.append(tokens[index])
                index += 1
        tokens = out
    return tuple(tokens)


def structural(tokens: tuple[str, ...]) -> tuple[str, ...]:
    return collapse_braces(
        [
            STRICT_ALIASES.get(token, token)
            for token in tokens
            if token not in {"\\left", "\\right"}
        ]
    )


def format_diagnostic(tokens: tuple[str, ...]) -> tuple[str, ...]:
    return collapse_braces(
        [
            STRICT_ALIASES.get(token, token)
            for token in tokens
            if token not in FORMAT_DROP
        ]
    )


def length_bin(count: int) -> str:
    if count < 10:
        return "<10"
    if count < 15:
        return "10-14"
    if count < 20:
        return "15-19"
    if count < 30:
        return "20-29"
    return "30+"


def fraction(rows: list[dict], field: str = "norm_match") -> float:
    return sum(bool(row[field]) for row in rows) / len(rows) if rows else 0.0


def bootstrap_ci(
    ids: list[str],
    a: dict[str, dict],
    b: dict[str, dict],
    writer: dict[str, str],
    *,
    cluster: bool,
    resamples: int = 4000,
    seed: int = 20261212,
) -> dict:
    rng = np.random.default_rng(seed)
    values = []
    if cluster:
        writers = sorted(set(writer.values()))
        groups = {w: [sid for sid in ids if writer[sid] == w] for w in writers}
        for _ in range(resamples):
            picked = rng.choice(writers, size=len(writers), replace=True)
            xs = [sid for w in picked for sid in groups[w]]
            values.append(
                mean(bool(b[sid]["norm_match"]) for sid in xs)
                - mean(bool(a[sid]["norm_match"]) for sid in xs)
            )
    else:
        for _ in range(resamples):
            picked = rng.integers(0, len(ids), len(ids))
            xs = [ids[int(i)] for i in picked]
            values.append(
                mean(bool(b[sid]["norm_match"]) for sid in xs)
                - mean(bool(a[sid]["norm_match"]) for sid in xs)
            )
    low, mid, high = np.percentile(values, [2.5, 50, 97.5])
    return {
        "delta": fraction(list(b.values())) - fraction(list(a.values())),
        "ci95_low": float(low),
        "ci95_median": float(mid),
        "ci95_high": float(high),
        "resamples": resamples,
        "cluster": "writer_id" if cluster else "sample_id",
    }


def adapter_train_labels() -> set[str] | None:
    path = ROOT.parent / "cv_bundle" / "manifests" / "train.jsonl.gz"
    if not path.is_file():
        return None
    labels = set()
    with gzip.open(path, "rt", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                labels.add(analyze_latex(json.loads(line)["gt"]).latex)
    return labels


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument(
        "--out-json", type=Path, default=OUT / "e2b_photo_test_210_results.json"
    )
    parser.add_argument(
        "--out-csv", type=Path, default=OUT / "e2b_photo_test_210_results.csv"
    )
    parser.add_argument(
        "--errors-csv", type=Path, default=REPORTS / "e2b_error_cases.csv"
    )
    args = parser.parse_args()

    manifest = read_jsonl(DATA_ROOT / "manifests/photo_test.jsonl")
    by_id = {row["sample_id"]: row for row in manifest}
    ids = [row["sample_id"] for row in manifest]
    if len(ids) != 210 or len(set(ids)) != 210:
        raise SystemExit("E2-B manifest must contain exactly 210 unique rows")
    writer = {row["sample_id"]: row["writer_id"] for row in manifest}

    formula_rows = read_json(FORMULAS)["formulas"]
    categories = {row["number"]: row["category"] for row in formula_rows}
    category = {
        sid: categories[int(sid.rsplit("_", 1)[1])] for sid in ids
    }
    category_names = sorted(set(category.values()))

    models: dict[str, dict] = {}
    for model in args.models:
        run = RUNS / f"phase5-e2b-{model}-photo_test_210"
        metrics_path = run / "scored/metrics.json"
        samples_path = run / "scored/sample_metrics.jsonl"
        predictions_path = run / "predictions.jsonl"
        if not (
            metrics_path.is_file()
            and samples_path.is_file()
            and predictions_path.is_file()
        ):
            print(f"[skip] {model}: complete scored artifacts not found")
            continue
        metrics = read_json(metrics_path)
        sample_rows = read_jsonl(samples_path)
        predictions = {row["sample_id"]: row for row in read_jsonl(predictions_path)}
        if len(sample_rows) != len(ids) or set(predictions) != set(ids):
            raise SystemExit(f"{model}: incomplete or duplicate sample coverage")
        models[model] = {
            "label": LABELS[model],
            "run_id": run.name,
            "metrics": metrics,
            "samples": {row["sample_id"]: row for row in sample_rows},
            "predictions": predictions,
        }
    if not models:
        raise SystemExit("no scored E2-B runs found")

    overall = []
    for model, data in models.items():
        m = data["metrics"]
        overall.append(
            {
                "model": model,
                "label": data["label"],
                "run_id": data["run_id"],
                "samples": len(data["samples"]),
                "norm_em": m["norm_em"],
                "raw_em": m["raw_em"],
                "ser": m["ser"],
                "ned": m["ned"],
                "render_rate": m["render_rate"],
                "failure_rate": m["failure_rate"],
                "p50_ms": m["p50_ms"],
                "p95_ms": m["p95_ms"],
                "peak_allocated_mib": m.get("peak_allocated_mib"),
            }
        )

    writers = [f"member{i}" for i in range(1, 8)]
    tags = sorted({tag for row in manifest for tag in row["tags"]})
    groups: dict[str, dict] = {}
    for model, data in models.items():
        samples = data["samples"]
        groups[model] = {
            "writer": {
                w: {
                    "n": sum(writer[sid] == w for sid in ids),
                    "norm_em": fraction(
                        [samples[sid] for sid in ids if writer[sid] == w]
                    ),
                }
                for w in writers
            },
            "category": {
                c: {
                    "n": sum(category[sid] == c for sid in ids),
                    "norm_em": fraction(
                        [samples[sid] for sid in ids if category[sid] == c]
                    ),
                }
                for c in category_names
            },
            "tag": {
                tag: {
                    "n": sum(tag in by_id[sid]["tags"] for sid in ids),
                    "norm_em": fraction(
                        [samples[sid] for sid in ids if tag in by_id[sid]["tags"]]
                    ),
                }
                for tag in tags
            },
            "length": {
                bucket: {
                    "n": sum(
                        length_bin(by_id[sid]["token_count"]) == bucket
                        for sid in ids
                    ),
                    "norm_em": fraction(
                        [
                            samples[sid]
                            for sid in ids
                            if length_bin(by_id[sid]["token_count"]) == bucket
                        ]
                    ),
                }
                for bucket in LENGTH_BINS
            },
        }

    diagnostics: dict[str, dict] = {}
    for model, data in models.items():
        samples = data["samples"]
        predictions = data["predictions"]
        structural_correct = 0
        format_correct = 0
        format_only = 0
        for sid in ids:
            gold = analyze_latex(by_id[sid]["latex_target"]).tokens
            pred = analyze_latex(predictions[sid]["latex_pred"]).tokens
            is_structural = structural(pred) == structural(gold)
            is_format = format_diagnostic(pred) == format_diagnostic(gold)
            structural_correct += is_structural
            format_correct += is_format
            if not samples[sid]["norm_match"] and is_format:
                format_only += 1
        errors = [samples[sid] for sid in ids if not samples[sid]["norm_match"]]
        diagnostics[model] = {
            "official_norm_em": fraction(list(samples.values())),
            "structural_diagnostic": structural_correct / len(ids),
            "format_diagnostic": format_correct / len(ids),
            "format_only_errors": format_only,
            "errors": len(errors),
            "error_edit_median": median(row["symbol_edits"] for row in errors)
            if errors
            else 0,
            "error_edit_mean": mean(row["symbol_edits"] for row in errors)
            if errors
            else 0.0,
            "error_edit_le_1": sum(row["symbol_edits"] <= 1 for row in errors),
            "error_edit_le_2": sum(row["symbol_edits"] <= 2 for row in errors),
            "note": (
                "structural removes left/right and single-token braces; format also "
                "removes limits/spacing controls. Both are descriptive only."
            ),
        }

    cross: dict[str, dict] = {}
    model_names = list(models)
    for i, a in enumerate(model_names):
        for b in model_names[i + 1 :]:
            ca = {sid for sid in ids if models[a]["samples"][sid]["norm_match"]}
            cb = {sid for sid in ids if models[b]["samples"][sid]["norm_match"]}
            cross[f"{a}__{b}"] = {
                "both": len(ca & cb),
                f"only_{a}": len(ca - cb),
                f"only_{b}": len(cb - ca),
                "neither": len(set(ids) - ca - cb),
            }

    bootstrap = {}
    for i, a in enumerate(model_names):
        for b in model_names[i + 1 :]:
            bootstrap[f"{a}__{b}"] = {
                "sample": bootstrap_ci(
                    ids, models[a]["samples"], models[b]["samples"], writer,
                    cluster=False,
                ),
                "writer_cluster": bootstrap_ci(
                    ids, models[a]["samples"], models[b]["samples"], writer,
                    cluster=True,
                ),
            }

    labels = {analyze_latex(row["latex_target"]).latex for row in manifest}
    adapter_labels = adapter_train_labels()
    adapter_overlap = None
    if adapter_labels is not None:
        overlap = labels & adapter_labels
        adapter_overlap = {
            "adapter_train_labels": len(adapter_labels),
            "photo_labels": len(labels),
            "seen_in_adapter_train": len(overlap),
            "seen_fraction": len(overlap) / len(labels),
            "note": (
                "E2-B formulas were generated from official CROHME test labels "
                "after excluding adapter train/val/dev and repo train/val; "
                "zero overlap is expected."
            ),
        }

    payload = {
        "schema": "cogniverse-e2b-photo-test-210-analysis-v1",
        "generated_at": "2026-12-14",
        "protocol": {
            "split": "photo_test",
            "data_root": str(DATA_ROOT.relative_to(ROOT)),
            "samples": len(ids),
            "writers": 7,
            "categories": 7,
            "formula_source": "official CROHME test2014/2016/2019 labels",
            "training_disjoint": True,
            "manifest_sha256": read_json(
                DATA_ROOT / "photo_test/fingerprint.json"
            )["manifest_sha256"],
            "official_normalizer": "latex-v2-strict",
            "preprocessing": {
                "bttr": "configs/bttr_photo.yaml: binarize=always, max_width=450",
                "qwen3vl_zero": "RGB, image_min_pixels=65536, image_max_pixels=262144, no binarization",
                "qwen3vl_lora": "RGB, image_min_pixels=65536, image_max_pixels=262144, no binarization",
            },
            "note": (
                "Supplementary test-only photo set; formulas are disjoint from "
                "adapter and repository training/validation labels. Not used for "
                "training, prompt selection, checkpoint selection or tuning."
            ),
        },
        "overall": overall,
        "groups": groups,
        "diagnostics": diagnostics,
        "cross_model": cross,
        "bootstrap": bootstrap,
        "adapter_label_overlap": adapter_overlap,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="", encoding="utf-8") as file:
        writer_csv = csv.DictWriter(file, fieldnames=list(overall[0]))
        writer_csv.writeheader()
        writer_csv.writerows(overall)

    error_fields = [
        "model",
        "sample_id",
        "writer_id",
        "category",
        "tags",
        "token_count",
        "latex_target",
        "latex_pred",
        "raw_output",
        "status",
        "error_code",
        "symbol_edits",
        "target_tokens",
    ]
    error_rows = []
    for model, data in models.items():
        for sid in ids:
            sample = data["samples"][sid]
            if sample["norm_match"]:
                continue
            prediction = data["predictions"][sid]
            error_rows.append(
                {
                    "model": model,
                    "sample_id": sid,
                    "writer_id": by_id[sid]["writer_id"],
                    "category": category[sid],
                    "tags": "|".join(by_id[sid]["tags"]),
                    "token_count": by_id[sid]["token_count"],
                    "latex_target": by_id[sid]["latex_target"],
                    "latex_pred": prediction["latex_pred"],
                    "raw_output": prediction["raw_output"],
                    "status": prediction["status"],
                    "error_code": prediction["error_code"],
                    "symbol_edits": sample["symbol_edits"],
                    "target_tokens": sample["target_tokens"],
                }
            )
    args.errors_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.errors_csv.open("w", newline="", encoding="utf-8") as file:
        writer_csv = csv.DictWriter(file, fieldnames=error_fields)
        writer_csv.writeheader()
        writer_csv.writerows(error_rows)

    print(
        json.dumps(
            {
                "runs": {model: data["run_id"] for model, data in models.items()},
                "overall": overall,
                "outputs": {
                    "json": str(args.out_json),
                    "csv": str(args.out_csv),
                    "errors": str(args.errors_csv),
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
