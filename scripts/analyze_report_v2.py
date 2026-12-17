#!/usr/bin/env python3
"""CPU-only supplementary analyses for the V2 report revision.

Reads frozen manifests, predictions, scored metrics and SymLG artifacts only.
It does not change any prediction, scoring protocol or model artifact.
"""

from __future__ import annotations

import collections
import csv
import json
import math
import random
import statistics
from pathlib import Path

import numpy as np

from cogniverse.common.latex import analyze_latex, structure

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/summary/report_v2_analysis.json"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
ALIASES = {
    r"\to": r"\rightarrow",
    r"\le": r"\leq",
    r"\ge": r"\geq",
    r"\ne": r"\neq",
    r"\lt": "<",
    r"\gt": ">",
}
# Broad format diagnostic (layer B in the report): layer A plus removal of
# layout/spacing controls and folding of single-token braces.  \ldots/\cdots
# remain distinct.  This is diagnostic only, not an official equivalence.
FORMAT_DROP = {
    r"\left",
    r"\right",
    r"\limits",
    r"\,",
    r"\;",
    r"\!",
    r"\quad",
    r"\qquad",
    r"\ ",
    r"\displaystyle",
}


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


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


def layer_b_tokens(raw: str) -> tuple[str, ...]:
    tokens = analyze_latex(raw).tokens
    return collapse_braces(
        [ALIASES.get(token, token) for token in tokens if token not in FORMAT_DROP]
    )


def layer_b_match(pred_raw: str, gold_raw: str) -> bool:
    return layer_b_tokens(pred_raw) == layer_b_tokens(gold_raw)


def load_manifest(split: str) -> list[dict]:
    return read_jsonl(ROOT / "data/manifests" / f"{split}.jsonl")


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def bootstrap_sample(
    values: list[int],
    *,
    resamples: int = 2000,
    seed: int = 42,
) -> dict:
    rng = random.Random(seed)
    n = len(values)
    estimates = [
        statistics.mean(values[rng.randrange(n)] for _ in range(n))
        for _ in range(resamples)
    ]
    return {
        "delta": statistics.mean(values),
        "ci95_low": percentile(estimates, 0.025),
        "ci95_high": percentile(estimates, 0.975),
        "resamples": resamples,
        "seed": seed,
        "unit": "sample_id",
    }


def bootstrap_writer_cluster(
    ids: list[str],
    values: dict[str, int],
    writer: dict[str, str],
    *,
    resamples: int,
    seed: int = 20261212,
) -> dict:
    rng = np.random.default_rng(seed)
    writers = sorted(set(writer.values()))
    groups = {w: [sid for sid in ids if writer[sid] == w] for w in writers}
    draws = []
    for _ in range(resamples):
        picked = rng.choice(writers, size=len(writers), replace=True)
        xs = [sid for w in picked for sid in groups[w]]
        draws.append(statistics.mean(values[sid] for sid in xs))
    low, _, high = np.percentile(draws, [2.5, 50, 97.5])
    return {
        "delta": statistics.mean(values[sid] for sid in ids),
        "ci95_low": float(low),
        "ci95_high": float(high),
        "resamples": resamples,
        "seed": seed,
        "unit": "writer_cluster(n=7)",
        "writers": len(writers),
    }


def audit_data() -> dict:
    split_names = ("train", "val", "test2014", "test2016", "test2019")
    rows = {split: load_manifest(split) for split in split_names}
    rows["test"] = rows["test2014"] + rows["test2016"] + rows["test2019"]
    vocab = {
        line.strip()
        for line in (
            ROOT / "third_party/BTTR/bttr/datamodule/dictionary.txt"
        ).read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    norm = {
        split: [analyze_latex(row["latex_target"]).latex for row in data]
        for split, data in rows.items()
    }
    train_labels = collections.Counter(norm["train"])
    val_labels = collections.Counter(norm["val"])
    train_set = set(train_labels)
    val_set = set(val_labels)
    summary = {}
    for split, data in rows.items():
        tokens = [analyze_latex(row["latex_target"]).tokens for row in data]
        lengths = [len(t) for t in tokens]
        widths = [row["width"] for row in data]
        areas = [row["width"] * row["height"] for row in data]
        tag_counts = collections.Counter(
            tag for sequence in tokens for tag in structure(sequence)
        )
        label_counts = collections.Counter(norm[split])
        n = len(data)
        summary[split] = {
            "n": n,
            "unique_labels": len(label_counts),
            "unique_label_fraction": len(label_counts) / n,
            "labels_repeated": sum(v > 1 for v in label_counts.values()),
            "max_label_copies": max(label_counts.values()),
            "token_length_mean": statistics.mean(lengths),
            "token_length_median": statistics.median(lengths),
            "token_length_p90": sorted(lengths)[int(0.9 * len(lengths))],
            "token_length_max": max(lengths),
            "length_bins_pct": {
                name: 100.0
                * sum(
                    (len(t) < 10)
                    if name == "<10"
                    else (10 <= len(t) < 20)
                    if name == "10-19"
                    else (20 <= len(t) < 30)
                    if name == "20-29"
                    else (len(t) >= 30)
                    for t in tokens
                )
                / n
                for name in ("<10", "10-19", "20-29", "30+")
            },
            "tag_prevalence_pct": {
                tag: 100.0 * tag_counts[tag] / n
                for tag in (
                    "plain",
                    "fraction",
                    "root",
                    "superscript",
                    "subscript",
                    "integral_sum",
                    "nested",
                )
            },
            "width_median": statistics.median(widths),
            "area_median": statistics.median(areas),
            "area_mean": statistics.mean(areas),
            "pixels_over_320k": sum(a > 320000 for a in areas),
            "oov_tokens": sum(
                token not in vocab for row in data for token in row["latex_raw"].split()
            ),
        }
        covered = [
            label for label in norm[split] if label in train_set
        ]
        summary[split]["sample_label_in_train"] = len(covered)
        summary[split]["sample_label_in_train_pct"] = 100.0 * len(covered) / n
        summary[split]["unique_label_in_train"] = sum(
            1 for label in label_counts if label in train_set
        )
        summary[split]["sample_label_in_train_or_val"] = sum(
            label in (train_set | val_set) for label in norm[split]
        )
        summary[split]["unique_label_in_train_or_val"] = sum(
            1 for label in label_counts if label in (train_set | val_set)
        )
    # Exact image/pHash overlap checks.
    pixel = {
        split: {row["pixel_sha256"] for row in rows[split]}
        for split in ("train", "val", "test")
    }
    phash = {
        split: {row["phash"] for row in rows[split]}
        for split in ("train", "val", "test")
    }
    summary["image_overlap"] = {
        "pixel_train_val": len(pixel["train"] & pixel["val"]),
        "pixel_train_test": len(pixel["train"] & pixel["test"]),
        "pixel_val_test": len(pixel["val"] & pixel["test"]),
        "phash_train_val": len(phash["train"] & phash["val"]),
        "phash_train_test": len(phash["train"] & phash["test"]),
        "phash_val_test": len(phash["val"] & phash["test"]),
        "writer_overlap_train_val": len(
            {r.get("writer_id") for r in rows["train"] if r.get("writer_id")}
            & {r.get("writer_id") for r in rows["val"] if r.get("writer_id")}
        ),
        "group_overlap_train_val": len(
            {r.get("group_id") for r in rows["train"]}
            & {r.get("group_id") for r in rows["val"]}
        ),
    }
    # BTTR internal-val error split by whether the normalized label appears in train.
    val_label_by_id = {
        row["sample_id"]: analyze_latex(row["latex_target"]).latex
        for row in rows["val"]
    }
    val_metrics = {
        row["sample_id"]: row
        for row in read_jsonl(
            ROOT
            / "results/runs/phase2-bttr-val-b10l200/bttr/scored/sample_metrics.jsonl"
        )
    }
    seen_flags = {
        sid: bool(train_labels.get(val_label_by_id[sid], 0) > 0)
        for sid in val_metrics
    }
    ss = [sid for sid in val_metrics if seen_flags[sid]]
    us = [sid for sid in val_metrics if not seen_flags[sid]]
    repeated_val = collections.Counter(val_label_by_id.values())
    val_seen_analysis = {
        "seen_n": len(ss),
        "seen_pct": 100.0 * len(ss) / len(val_metrics),
        "seen_bttr_norm_em": statistics.mean(
            bool(val_metrics[sid]["norm_match"]) for sid in ss
        ),
        "unseen_n": len(us),
        "unseen_bttr_norm_em": statistics.mean(
            bool(val_metrics[sid]["norm_match"]) for sid in us
        ),
        "seen_minus_unseen_pp": 100.0
        * (
            statistics.mean(bool(val_metrics[sid]["norm_match"]) for sid in ss)
            - statistics.mean(bool(val_metrics[sid]["norm_match"]) for sid in us)
        ),
        "val_repeated_label_samples": sum(
            repeated_val[val_label_by_id[sid]] > 1 for sid in val_metrics
        ),
        "val_repeated_label_bttr_norm_em": statistics.mean(
            bool(val_metrics[sid]["norm_match"])
            for sid in val_metrics
            if repeated_val[val_label_by_id[sid]] > 1
        ),
        "val_unique_label_bttr_norm_em": statistics.mean(
            bool(val_metrics[sid]["norm_match"])
            for sid in val_metrics
            if repeated_val[val_label_by_id[sid]] == 1
        ),
    }
    val_run = read_json(
        ROOT / "results/runs/phase2-bttr-val-b10l200/bttr/run_meta.json"
    )
    test_run = read_json(
        ROOT / "results/runs/phase5-e1-bttr-test2019/run_meta.json"
    )
    val_seen_analysis["bttr_val_run_settings"] = val_run["plan"]["model"]["settings"]
    val_seen_analysis["bttr_e1_test2019_settings"] = test_run["plan"]["model"]["settings"]
    val_seen_analysis["same_checkpoint_sha"] = (
        val_run["plan"]["model"]["checkpoint_sha256"]
        == test_run["plan"]["model"]["checkpoint_sha256"]
    )
    val_seen_analysis["vlm_zero_val884_p6_norm_em"] = read_json(
        ROOT / "results/runs/phase5-vlm-zero-p6-val884/scored/metrics.json"
    )["norm_em"]
    val_seen_analysis["vlm_zero_e1_pooled_norm_em"] = read_json(
        ROOT / "results/summary/bootstrap.json"
    )["pooled"]["qwen3vl_zero"]["norm_em"]
    return {
        "splits": summary,
        "val_bt3_gap_diagnostics": val_seen_analysis,
    }


def load_photo_manifest(kind: str) -> tuple[list[dict], Path]:
    if kind == "e2":
        path = ROOT / "data/manifests/photo_test.jsonl"
    else:
        path = ROOT / "data/photo_test/testonly_210/data_root/manifests/photo_test.jsonl"
    return read_jsonl(path), path


def prediction_path(kind: str, model: str) -> Path:
    if kind == "e2":
        return ROOT / f"results/runs/phase5-e2-{model}-photo_test"
    return ROOT / f"results/runs/phase5-e2b-{model}-photo_test_210"


def load_symlg_per_sample() -> tuple[dict[str, dict[str, dict[str, bool]]], dict[str, dict[str, set[str]]]]:
    out: dict[str, dict[str, dict[str, bool]]] = {"e1": {}, "e2": {}, "e2b": {}}
    evaluated = {"e1": {}, "e2": {}, "e2b": {}}
    e1 = {}
    for row in csv.DictReader(
        (ROOT / "results/summary/structural_exp_rate_samples.csv").open(encoding="utf-8")
    ):
        e1.setdefault(row["model"], {})[row["sample_id"]] = bool(
            int(row["official_correct"])
        )
        if int(row["evaluated"]):
            evaluated["e1"].setdefault(row["model"], set()).add(row["sample_id"])
    out["e1"] = e1
    for kind, name in (("e2", "e2_symlg_samples.csv"), ("e2b", "e2b_symlg_samples.csv")):
        table: dict[str, dict[str, bool]] = {}
        for row in csv.DictReader(
            (ROOT / "results/summary" / name).open(encoding="utf-8")
        ):
            table.setdefault(row["model"], {})[row["sample_id"]] = bool(
                int(row["official_correct"])
            )
        out[kind] = table
        evaluated[kind]["all"] = {sid for sid in table["qwen3vl_lora"]}
    return out, evaluated


def analyze_protocols() -> dict:
    symlg, symlg_evaluated = load_symlg_per_sample()
    result: dict[str, dict] = {"e1": {}, "e2": {}, "e2b": {}}

    # ---------- E1 ----------
    gold_e1 = {}
    splits = ("test2014", "test2016", "test2019")
    for split in splits:
        for row in load_manifest(split):
            gold_e1[row["sample_id"]] = row["latex_target"]
    preds_e1: dict[str, dict[str, dict]] = {m: {} for m in MODELS}
    layer_a_e1: dict[str, dict[str, bool]] = {m: {} for m in MODELS}
    for model in MODELS:
        for split in splits:
            for row in read_jsonl(
                ROOT / f"results/runs/phase5-e1-{model}-{split}/predictions.jsonl"
            ):
                preds_e1[model][row["sample_id"]] = row
            for row in read_jsonl(
                ROOT
                / f"results/runs/phase5-e1-{model}-{split}/scored/sample_metrics.jsonl"
            ):
                layer_a_e1[model][row["sample_id"]] = bool(row["norm_match"])
    ids_e1 = sorted(gold_e1)
    layer_b_e1 = {
        model: {
            sid: layer_b_match(
                preds_e1[model][sid]["latex_pred"], gold_e1[sid]
            )
            for sid in ids_e1
        }
        for model in MODELS
    }
    result["e1"]["metrics"] = {
        model: {
            "layer_a": statistics.mean(layer_a_e1[model][sid] for sid in ids_e1),
            "layer_b": statistics.mean(layer_b_e1[model][sid] for sid in ids_e1),
            "symlg": statistics.mean(
                symlg["e1"][model].get(sid, False)
                for sid in ids_e1
                if sid in symlg_evaluated["e1"].get(model, set())
            ),
        }
        for model in MODELS
    }
    pairs_e1 = {}
    for metric, table in (
        ("layer_a", layer_a_e1),
        ("layer_b", layer_b_e1),
        ("symlg", symlg["e1"]),
    ):
        eval_ids = (
            [
                s
                for s in ids_e1
                if s in symlg_evaluated["e1"].get("qwen3vl_lora", set())
                and s in symlg_evaluated["e1"].get("qwen3vl_zero", set())
            ]
            if metric == "symlg"
            else ids_e1
        )
        diff = [
            int(table["qwen3vl_lora"].get(s, False))
            - int(table["qwen3vl_zero"].get(s, False))
            for s in eval_ids
        ]
        pairs_e1[metric] = bootstrap_sample(diff, resamples=2000, seed=42)
    result["e1"]["paired_m3_minus_m2"] = pairs_e1
    result["e1"]["n"] = len(ids_e1)

    # ---------- E2 / E2-B ----------
    for kind, resamples in (("e2", 2000), ("e2b", 4000)):
        manifest, _ = load_photo_manifest(kind)
        gold = {row["sample_id"]: row["latex_target"] for row in manifest}
        writer = {row["sample_id"]: row["writer_id"] for row in manifest}
        ids = [row["sample_id"] for row in manifest]
        preds = {}
        layer_a = {}
        for model in MODELS:
            run = prediction_path(kind, model)
            pred_rows = {
                row["sample_id"]: row
                for row in read_jsonl(run / "predictions.jsonl")
            }
            preds[model] = pred_rows
            layer_a[model] = {
                row["sample_id"]: bool(row["norm_match"])
                for row in read_jsonl(run / "scored/sample_metrics.jsonl")
            }
        layer_b = {
            model: {
                sid: layer_b_match(preds[model][sid]["latex_pred"], gold[sid])
                for sid in ids
            }
            for model in MODELS
        }
        result[kind]["metrics"] = {
            model: {
                "layer_a": statistics.mean(layer_a[model][sid] for sid in ids),
                "layer_b": statistics.mean(layer_b[model][sid] for sid in ids),
                "symlg": statistics.mean(
                    symlg[kind][model].get(sid, False) for sid in ids
                ),
            }
            for model in MODELS
        }
        pairs = {}
        for metric, table in (
            ("layer_a", layer_a),
            ("layer_b", layer_b),
            ("symlg", symlg[kind]),
        ):
            diff = {
                sid: int(table["qwen3vl_lora"].get(sid, False))
                - int(table["qwen3vl_zero"].get(sid, False))
                for sid in ids
            }
            pairs[metric] = bootstrap_writer_cluster(
                ids, diff, writer, resamples=resamples
            )
        result[kind]["paired_m3_minus_m2"] = pairs
        result[kind]["n"] = len(ids)
        result[kind]["writers"] = len(set(writer.values()))
    return result


def analyze_e5_did() -> dict:
    conditions = (
        "blur_light",
        "blur_heavy",
        "rotate_light",
        "rotate_heavy",
        "illumination_light",
        "illumination_heavy",
    )
    samples: dict[str, dict[str, dict[str, bool]]] = {}
    for model in MODELS:
        samples[model] = {}
        for cond in ("clean",) + conditions:
            run = ROOT / f"results/runs/phase5-e5-{model}-{cond}"
            samples[model][cond] = {
                row["sample_id"]: bool(row["norm_match"])
                for row in read_jsonl(run / "scored/sample_metrics.jsonl")
            }
    ids = sorted(samples["bttr"]["clean"])
    if any(set(samples[m][c]) != set(ids) for m in MODELS for c in samples[m]):
        raise ValueError("E5 sample IDs differ across models/conditions")
    pairs = (
        ("bttr", "qwen3vl_zero"),
        ("bttr", "qwen3vl_lora"),
        ("qwen3vl_zero", "qwen3vl_lora"),
    )
    out = {}
    rng = np.random.default_rng(20261212)
    # One shared set of resampled index arrays for all comparisons.
    draws = rng.integers(0, len(ids), size=(5000, len(ids)))
    for cond in conditions:
        out[cond] = {}
        for left, right in pairs:
            dd = np.array(
                [
                    (
                        int(samples[left][cond][sid])
                        - int(samples[left]["clean"][sid])
                    )
                    - (
                        int(samples[right][cond][sid])
                        - int(samples[right]["clean"][sid])
                    )
                    for sid in ids
                ],
                dtype=np.float64,
            )
            boot = dd[draws].mean(axis=1)
            low, median, high = np.percentile(boot, [2.5, 50, 97.5])
            out[cond][f"{left}_minus_{right}"] = {
                "delta_dd": float(dd.mean()),
                "ci95_low": float(low),
                "ci95_high": float(high),
                "resamples": 5000,
                "seed": 20261212,
                "definition": "(left_condition-left_clean) - (right_condition-right_clean)",
            }
    out["conditions"] = list(conditions)
    out["ids"] = len(ids)
    return out


def analyze_photo_length_standardized() -> dict:
    e2 = read_json(ROOT / "results/summary/e2_photo_test_results.json")
    e2b = read_json(ROOT / "results/summary/e2b_photo_test_210_results.json")
    bins = ("<10", "10-14", "15-19", "20-29", "30+")
    weights = {
        b: e2b["groups"]["qwen3vl_lora"]["length"][b]["n"] / 210 for b in bins
    }
    values = {}
    for name, data in (("e2", e2), ("e2b", e2b)):
        values[name] = {}
        for model in MODELS:
            values[name][model] = sum(
                weights[b] * data["groups"][model]["length"][b]["norm_em"]
                for b in bins
            )
        values[name]["m3_minus_m2"] = (
            values[name]["qwen3vl_lora"] - values[name]["qwen3vl_zero"]
        )
    return {
        "weights_e2b_length_distribution": weights,
        "e2_poststratified_to_e2b_length": values["e2"],
        "e2b_observed": values["e2b"],
        "e2_gain_minus_e2b_gain_pp": 100.0
        * (values["e2"]["m3_minus_m2"] - values["e2b"]["m3_minus_m2"]),
        "note": "Post-stratification on token-length bins only; residual structure/image/collection differences remain.",
    }


def main() -> None:
    payload = {
        "schema": "cogniverse-report-v2-analysis-v1",
        "data_audit": audit_data(),
        "protocols": analyze_protocols(),
        "e5_paired_did": analyze_e5_did(),
        "photo_length_standardized": analyze_photo_length_standardized(),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
