#!/usr/bin/env python3
"""CPU-only E4-25 exploratory analysis on frozen unified-runner outputs.

Reads the repository's ``results/runs/phase5-e4-25-*`` runs and compares them
with existing M2/M3 frozen runs. If the optional internal delivery records are
present under ``reports/e4/E4_25_delivery/``, it also cross-checks the delivery
manifest and integration checks. Produces ``results/summary/e4_25_results.json``
and ``.csv`` (and a markdown summary under ``docs/e4/E4_25_integration_report.md``
if ``--write-report`` is given). No inference and no modification of predictions.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import statistics
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import analyze_report_v2 as v2  # noqa: E402
from cogniverse.common.latex import analyze_latex, structure  # noqa: E402

RUNS = ROOT / "results/runs"
OUT = ROOT / "results/summary/e4_25_results.json"
CSV_OUT = ROOT / "results/summary/e4_25_results.csv"
DELIVERY = ROOT / "reports/e4/E4_25_delivery"
CKPT = ROOT / "checkpoints/qwen3vl_lora/e4-25"
E4_EPOCHS = (1, 2, 3)
M2 = "qwen3vl_zero"
M3 = "qwen3vl_lora"
E1_SPLITS = ("test2014", "test2016", "test2019")
E2_MANIFEST = ROOT / "data/manifests/photo_test.jsonl"
E2B_MANIFEST = (
    ROOT / "data/photo_test/testonly_210/data_root/manifests/photo_test.jsonl"
)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def load_gold_rows() -> dict:
    gold = {}
    for split in E1_SPLITS:
        for row in read_jsonl(ROOT / f"data/manifests/{split}.jsonl"):
            gold[row["sample_id"]] = {
                "split": split,
                "split_group": "e1",
                "latex_target": row["latex_target"],
                "token_count": row["token_count"],
                "tags": list(row.get("tags") or []),
                "writer_id": row.get("writer_id"),
                "group_id": row.get("group_id"),
            }
    for group, path in (("e2", E2_MANIFEST), ("e2b", E2B_MANIFEST)):
        for row in read_jsonl(path):
            gold[row["sample_id"]] = {
                "split": "photo_test" if group == "e2" else "photo_test_210",
                "split_group": group,
                "latex_target": row["latex_target"],
                "token_count": row["token_count"],
                "tags": list(row.get("tags") or []),
                "writer_id": row.get("writer_id"),
                "group_id": row.get("group_id"),
            }
    return gold


def run_paths(kind: str, model_label: str, epoch: int | None = None) -> list[Path]:
    """Return run directories for a model/group/split."""
    if model_label == "e4":
        assert epoch is not None
    if kind.startswith("e1-"):
        split = kind.split("-", 1)[1]
        if model_label == "e4":
            return [RUNS / f"phase5-e4-25-epoch{epoch}-{split}"]
        return [RUNS / f"phase5-e1-{model_label}-{split}"]
    if kind == "e2":
        if model_label == "e4":
            return [RUNS / f"phase5-e4-25-epoch{epoch}-photo_test"]
        return [RUNS / f"phase5-e2-{model_label}-photo_test"]
    if kind == "e2b":
        if model_label == "e4":
            return [RUNS / f"phase5-e4-25-epoch{epoch}-photo_test_210"]
        return [RUNS / f"phase5-e2b-{model_label}-photo_test_210"]
    raise ValueError(kind)


def load_run(run_dir: Path, gold: dict) -> dict:
    metrics_path = run_dir / "scored/metrics.json"
    samples_path = run_dir / "scored/sample_metrics.jsonl"
    pred_path = run_dir / "predictions.jsonl"
    if not (metrics_path.is_file() and samples_path.is_file() and pred_path.is_file()):
        raise FileNotFoundError(
            f"Missing scored artifacts in {run_dir.relative_to(ROOT)}; "
            "run scripts/run_phase5_e4.sh first"
        )
    metrics = read_json(metrics_path)
    sample_rows = read_jsonl(samples_path)
    preds = {row["sample_id"]: row for row in read_jsonl(pred_path)}
    if set(preds) != {row["sample_id"] for row in sample_rows} or set(preds) - set(gold):
        raise ValueError(f"Sample coverage mismatch in {run_dir}")
    layer_a = {row["sample_id"]: bool(row["norm_match"]) for row in sample_rows}
    layer_b = {
        sid: v2.layer_b_match(preds[sid]["latex_pred"], gold[sid]["latex_target"])
        for sid in preds
    }
    return {
        "metrics": metrics,
        "sample_metrics": {row["sample_id"]: row for row in sample_rows},
        "predictions": preds,
        "layer_a": layer_a,
        "layer_b": layer_b,
        "run_dir": run_dir,
    }


def load_symlg_kind(kind: str) -> tuple[dict[str, dict[str, bool]], dict[str, set[str]]]:
    """Return ({model: {sample_id: correct}}, {model: evaluated ids})."""
    out: dict[str, dict[str, bool]] = {}
    evaluated: dict[str, set[str]] = {}
    for name, target in (
        ("structural_exp_rate_samples.csv", "e1"),
        ("e2_symlg_samples.csv", "e2"),
        ("e2b_symlg_samples.csv", "e2b"),
        ("e4_25_symlg_samples.csv", kind),
    ):
        path = ROOT / "results/summary" / name
        if not path.is_file():
            continue
        for row in csv.DictReader(path.open(encoding="utf-8")):
            if name == "e4_25_symlg_samples.csv":
                if kind == "e1":
                    if not row["dataset"].startswith("e1-"):
                        continue
                elif row["dataset"] != target:
                    continue
            elif target != kind:
                continue
            model = row["model"]
            out.setdefault(model, {})[row["sample_id"]] = bool(
                int(row["official_correct"])
            )
            if int(row.get("evaluated", "1")):
                evaluated.setdefault(model, set()).add(row["sample_id"])
    return out, evaluated


def mean(values: list[bool]) -> float:
    return statistics.mean(values) if values else 0.0


def metric_table(
    data: dict[str, dict],
    ids: list[str],
    symlg_eval_ids: list[str],
    symlg_key: str,
) -> dict:
    out = {}
    for label in ("e4", M3, M2):
        entry = data[label]
        key = symlg_key if label == "e4" else label
        sym = entry.get("symlg_raw", {})
        sym_ids = [sid for sid in symlg_eval_ids if sid in entry["symlg"]]
        out[label] = {
            "layer_a": mean([entry["layer_a"][sid] for sid in ids]),
            "layer_b": mean([entry["layer_b"][sid] for sid in ids]),
            "symlg": mean([entry["symlg"][sid] for sid in sym_ids]),
            "symlg_n": len(sym_ids),
        }
    return out


def compare_pair(
    left: dict[str, dict],
    right: dict[str, dict],
    ids: list[str],
    writer: dict[str, str] | None,
    *,
    metric: str,
    resamples: int,
) -> dict:
    if metric == "layer_a":
        table_l, table_r = left["layer_a"], right["layer_a"]
    elif metric == "layer_b":
        table_l, table_r = left["layer_b"], right["layer_b"]
    else:
        table_l, table_r = left["symlg"], right["symlg"]
        ids = [sid for sid in ids if sid in table_l and sid in table_r]
    diff = {sid: int(table_l[sid]) - int(table_r[sid]) for sid in ids}
    if writer is None:
        return v2.bootstrap_sample(
            [diff[sid] for sid in ids], resamples=resamples, seed=42
        )
    return v2.bootstrap_writer_cluster(
        ids, diff, writer, resamples=resamples, seed=20261212
    )


def grouped_rates(
    data: dict[str, dict],
    ids: list[str],
    gold: dict,
    field: str,
) -> dict:
    out = {}
    for label, entry in data.items():
        table = entry[f"layer_{field}"]
        groups: dict[str, list[bool]] = collections.defaultdict(list)
        for sid in ids:
            groups[gold[sid]].append(bool(table[sid]))
        out[label] = {
            group: {"n": len(values), "rate": mean(values)}
            for group, values in sorted(groups.items())
        }
    return out


def length_bin(count: int, *, e1: bool = False) -> str:
    if e1:
        if count <= 8:
            return "short(<=8)"
        if count <= 19:
            return "mid(9-19)"
        return "long(>=20)"
    if count < 10:
        return "<10"
    if count < 15:
        return "10-14"
    if count < 20:
        return "15-19"
    if count < 30:
        return "20-29"
    return "30+"


def label_overlap_audit() -> dict:
    def norm_labels(path: Path, field: str = "latex_target") -> list[str]:
        return [analyze_latex(row[field]).latex for row in read_jsonl(path)]

    train25 = norm_labels(ROOT / "data/manifests/train25.jsonl")
    train = norm_labels(ROOT / "data/manifests/train.jsonl")
    train25_set, train_set = set(train25), set(train)
    result = {
        "train25_rows": len(train25),
        "train25_unique_labels": len(train25_set),
        "train_rows": len(train),
        "train_unique_labels": len(train_set),
        "splits": {},
    }
    for name, path in (
        ("val", ROOT / "data/manifests/val.jsonl"),
        ("test2014", ROOT / "data/manifests/test2014.jsonl"),
        ("test2016", ROOT / "data/manifests/test2016.jsonl"),
        ("test2019", ROOT / "data/manifests/test2019.jsonl"),
        ("e2", E2_MANIFEST),
        ("e2b", E2B_MANIFEST),
    ):
        labels = norm_labels(path)
        result["splits"][name] = {
            "n": len(labels),
            "train25_label_overlap_n": sum(label in train25_set for label in labels),
            "train25_label_overlap_pct": 100.0
            * sum(label in train25_set for label in labels)
            / len(labels),
            "train_label_overlap_n": sum(label in train_set for label in labels),
            "train_label_overlap_pct": 100.0
            * sum(label in train_set for label in labels)
            / len(labels),
        }
    test_labels = sum(
        (
            norm_labels(ROOT / f"data/manifests/{split}.jsonl")
            for split in E1_SPLITS
        ),
        [],
    )
    result["splits"]["e1_all"] = {
        "n": len(test_labels),
        "train25_label_overlap_n": sum(label in train25_set for label in test_labels),
        "train25_label_overlap_pct": 100.0
        * sum(label in train25_set for label in test_labels)
        / len(test_labels),
        "train_label_overlap_n": sum(label in train_set for label in test_labels),
        "train_label_overlap_pct": 100.0
        * sum(label in train_set for label in test_labels)
        / len(test_labels),
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-report", action="store_true")
    args = parser.parse_args()

    gold = load_gold_rows()
    manifest_path = DELIVERY / "metadata/e4_run_manifest.json"
    checks_path = DELIVERY / "integration_checks.json"
    manifest = read_json(manifest_path) if manifest_path.is_file() else None
    if checks_path.is_file():
        checks = read_json(checks_path)
        if checks.get("status") != "PASS":
            raise SystemExit("E4 delivery integration checks are not PASS")
    manifest_training = manifest.get("training", {}) if manifest else {}

    # ----- Val884 recheck (three epochs) -----
    val_gold_ids = [
        row["sample_id"] for row in read_jsonl(ROOT / "data/manifests/val.jsonl")
    ]
    val_runs = {}
    for epoch in E4_EPOCHS:
        path = RUNS / f"phase5-e4-25-epoch{epoch}-val"
        data = load_run(path, {sid: {"latex_target": row["latex_target"]} for sid, row in {
            row["sample_id"]: row
            for row in read_jsonl(ROOT / "data/manifests/val.jsonl")
        }.items()})
        if set(data["layer_a"]) != set(val_gold_ids):
            raise ValueError(f"val coverage mismatch epoch{epoch}")
        val_runs[f"epoch{epoch}"] = {
            "run_id": path.name,
            "official_layer_a_norm_em": data["metrics"]["norm_em"],
            "official_ser": data["metrics"]["ser"],
            "official_ned": data["metrics"]["ned"],
            "official_render_rate": data["metrics"]["render_rate"],
            "official_failure_rate": data["metrics"]["failure_rate"],
            "official_p50_ms": data["metrics"]["p50_ms"],
            "official_peak_allocated_mib": data["metrics"].get("peak_allocated_mib"),
            "delivery_helper_norm_em": (
                read_json(DELIVERY / f"logs/val_metrics_epoch{epoch}.json")["norm_em"]
                if (DELIVERY / f"logs/val_metrics_epoch{epoch}.json").is_file()
                else None
            ),
            "eval_loss": manifest_training.get(f"eval_loss_epoch{epoch}"),
        }
    unified_ranking = sorted(
        E4_EPOCHS,
        key=lambda e: (
            -val_runs[f"epoch{e}"]["official_layer_a_norm_em"],
            float("inf")
            if val_runs[f"epoch{e}"]["eval_loss"] is None
            else val_runs[f"epoch{e}"]["eval_loss"],
            -e,
        ),
    )
    unified_selected = unified_ranking[0]

    # ----- Unified test/photo results for all epochs (layer A) -----
    epoch_results = {}
    for epoch in E4_EPOCHS:
        entry = {}
        for kind in ("e2", "e2b"):
            paths = run_paths(kind, "e4", epoch)
            data = load_run(paths[0], gold)
            ids = [sid for sid in gold if gold[sid]["split_group"] == kind]
            entry[kind] = {
                "run_id": paths[0].name,
                "n": len(ids),
                "layer_a": mean([data["layer_a"][sid] for sid in ids]),
                "ser": data["metrics"]["ser"],
                "ned": data["metrics"]["ned"],
                "render_rate": data["metrics"]["render_rate"],
                "failure_rate": data["metrics"]["failure_rate"],
                "p50_ms": data["metrics"]["p50_ms"],
                "peak_allocated_mib": data["metrics"].get("peak_allocated_mib"),
            }
        e1_ids = [sid for sid, g in gold.items() if g["split_group"] == "e1"]
        matches = {}
        split_entry = {}
        for split in E1_SPLITS:
            paths = run_paths(f"e1-{split}", "e4", epoch)
            data = load_run(paths[0], gold)
            split_ids = [sid for sid in gold if gold[sid]["split"] == split]
            split_entry[split] = {
                "run_id": paths[0].name,
                "n": len(split_ids),
                "layer_a": mean([data["layer_a"][sid] for sid in split_ids]),
                "ser": data["metrics"]["ser"],
                "ned": data["metrics"]["ned"],
                "render_rate": data["metrics"]["render_rate"],
                "failure_rate": data["metrics"]["failure_rate"],
                "p50_ms": data["metrics"]["p50_ms"],
                "peak_allocated_mib": data["metrics"].get("peak_allocated_mib"),
            }
            matches.update(data["layer_a"])
        entry["e1"] = {
            "run_id": "phase5-e4-25-epoch{}-(test2014+2016+2019)".format(epoch),
            "n": len(e1_ids),
            "layer_a": mean([matches[sid] for sid in e1_ids]),
            "splits": split_entry,
        }
        epoch_results[f"epoch{epoch}"] = entry

    # ----- Selected epoch (delivered epoch3) full comparison -----
    selected_epoch = (
        manifest["validation"]["selected_epoch"] if manifest else unified_selected
    )
    data_by_kind: dict[str, dict[str, dict]] = {}
    ids_by_kind: dict[str, list[str]] = {}
    writers_by_kind: dict[str, dict[str, str] | None] = {}
    for kind in ("e1", "e2", "e2b"):
        if kind == "e1":
            ids = [sid for sid, g in gold.items() if g["split_group"] == "e1"]
            writer = None
        else:
            ids = [sid for sid, g in gold.items() if g["split_group"] == kind]
            writer = {sid: gold[sid]["writer_id"] for sid in ids}
        ids_by_kind[kind] = sorted(ids)
        writers_by_kind[kind] = writer
        table = {}
        e4_data = {}
        for split in E1_SPLITS if kind == "e1" else [None]:
            run_dirs = (
                [RUNS / f"phase5-e4-25-epoch{selected_epoch}-{split}"]
                if kind == "e1"
                else run_paths(kind, "e4", selected_epoch)
            )
            data = load_run(run_dirs[0], gold)
            e4_data.update(
                {
                    sid: {
                        "layer_a": data["layer_a"][sid],
                        "layer_b": data["layer_b"][sid],
                    }
                    for sid in data["layer_a"]
                }
            )
        table["e4"] = {
            "layer_a": {sid: e4_data[sid]["layer_a"] for sid in ids},
            "layer_b": {sid: e4_data[sid]["layer_b"] for sid in ids},
        }
        for model in (M3, M2):
            if kind == "e1":
                merged_a, merged_b = {}, {}
                for split in E1_SPLITS:
                    data = load_run(run_paths(f"e1-{split}", model)[0], gold)
                    merged_a.update(data["layer_a"])
                    merged_b.update(data["layer_b"])
                table[model] = {
                    "layer_a": {sid: merged_a[sid] for sid in ids},
                    "layer_b": {sid: merged_b[sid] for sid in ids},
                }
            else:
                data = load_run(run_paths(kind, model)[0], gold)
                table[model] = {
                    "layer_a": {sid: data["layer_a"][sid] for sid in ids},
                    "layer_b": {sid: data["layer_b"][sid] for sid in ids},
                }
        data_by_kind[kind] = table

    # Attach SymLG tables and summaries.
    comparisons = {}
    for kind in ("e1", "e2", "e2b"):
        sym, sym_evaluated = load_symlg_kind(kind)
        table = data_by_kind[kind]
        for label, key in (("e4", f"e4_25_epoch{selected_epoch}"), (M3, M3), (M2, M2)):
            raw = sym.get(key, {})
            ev = sym_evaluated.get(key, set())
            table[label]["symlg"] = {
                sid: bool(raw.get(sid, False))
                for sid in ids_by_kind[kind]
                if sid in ev
            }
        common_eval = set(table["e4"]["symlg"]) & set(table[M3]["symlg"]) & set(
            table[M2]["symlg"]
        )
        sym_eval_ids = sorted(common_eval)
        metrics = metric_table(
            table,
            ids_by_kind[kind],
            sym_eval_ids,
            f"e4_25_epoch{selected_epoch}",
        )
        resamples = 2000 if kind in ("e1", "e2") else 4000
        pairs = {}
        for pair_left, pair_right in (("e4", M3), ("e4", M2), (M3, M2)):
            for metric in ("layer_a", "layer_b", "symlg"):
                metric_ids = sym_eval_ids if metric == "symlg" else ids_by_kind[kind]
                pairs[f"{pair_left}_minus_{pair_right}_{metric}"] = compare_pair(
                    table[pair_left],
                    table[pair_right],
                    metric_ids,
                    writers_by_kind[kind],
                    metric=metric,
                    resamples=resamples,
                )
        comparisons[kind] = {
            "n": len(ids_by_kind[kind]),
            "metrics": metrics,
            "paired": pairs,
        }

    # ----- Group breakdowns (descriptive) for selected epoch -----
    groups = {}
    for kind in ("e1", "e2", "e2b"):
        ids = ids_by_kind[kind]
        table = data_by_kind[kind]
        length_groups = {}
        for label in ("e4", M3, M2):
            by_len: dict[str, list[bool]] = collections.defaultdict(list)
            for sid in ids:
                by_len[length_bin(gold[sid]["token_count"], e1=(kind == "e1"))].append(
                    bool(table[label]["layer_a"][sid])
                )
            length_groups[label] = {
                group: {"n": len(vals), "rate": mean(vals)}
                for group, vals in sorted(by_len.items())
            }
        tag_groups = {}
        all_tags = sorted({tag for sid in ids for tag in gold[sid]["tags"]})
        for label in ("e4", M3, M2):
            tag_groups[label] = {
                tag: {
                    "n": sum(tag in gold[sid]["tags"] for sid in ids),
                    "rate": mean(
                        [
                            bool(table[label]["layer_a"][sid])
                            for sid in ids
                            if tag in gold[sid]["tags"]
                        ]
                    ),
                }
                for tag in all_tags
            }
        group_entry = {"length": length_groups, "tag": tag_groups}
        if kind != "e1":
            writers = sorted({gold[sid]["writer_id"] for sid in ids})
            group_entry["writer"] = {
                label: {
                    w: {
                        "n": sum(gold[sid]["writer_id"] == w for sid in ids),
                        "rate": mean(
                            [
                                bool(table[label]["layer_a"][sid])
                                for sid in ids
                                if gold[sid]["writer_id"] == w
                            ]
                        ),
                    }
                    for w in writers
                }
                for label in ("e4", M3, M2)
            }
        groups[kind] = group_entry

    # M1 reference values for E4 section context.
    m1_reference = {
        "e1": read_json(ROOT / "results/summary/bootstrap.json")["pooled"]["bttr"],
        "e2": next(
            r
            for r in read_json(ROOT / "results/summary/e2_photo_test_results.json")[
                "overall"
            ]
            if r["model"] == "bttr"
        ),
        "e2b": next(
            r
            for r in read_json(
                ROOT / "results/summary/e2b_photo_test_210_results.json"
            )["overall"]
            if r["model"] == "bttr"
        ),
        "val884_p6_vlm_zero": read_json(
            ROOT / "results/runs/phase5-vlm-zero-p6-val884/scored/metrics.json"
        )["norm_em"],
    }

    payload = {
        "schema": "cogniverse-e4-25-analysis-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "scope": "Exploratory E4-25 single-arm (1,988 frozen train25 rows, 3 epochs); M3 is a non-nested reference, not a strict 100% control.",
        "delivery": (
            {
                "zip_sha256": "ebd7b15e20cac6fb0b043cf99e221fa02cea67e96c0963d771bd43fae167976d",
                "manifest_run_id": manifest["run_id"],
                "selected_epoch": selected_epoch,
                "selected_adapter_sha256": manifest["artifacts"]["selected_adapter_sha256"],
                "adapter_dir": str(CKPT.relative_to(ROOT)),
                "training": {
                    "train_rows": manifest["data"]["train_rows"],
                    "val_rows": manifest["data"]["val_rows"],
                    "epochs": manifest["hyperparameters"]["epochs"],
                    "global_effective_batch": manifest["hyperparameters"]["global_effective_batch"],
                    "total_optimizer_steps": manifest["training"]["total_optimizer_steps"],
                    "train_runtime_s": manifest["training"]["train_runtime_s"],
                    "train_loss_first": manifest["training"]["train_loss_first"],
                    "train_loss_last": manifest["training"]["train_loss_last"],
                    "train_loss_mean": 0.09358,
                    "eval_loss_epoch1": manifest["training"]["eval_loss_epoch1"],
                    "eval_loss_epoch2": manifest["training"]["eval_loss_epoch2"],
                    "eval_loss_epoch3": manifest["training"]["eval_loss_epoch3"],
                    "peak_allocated_mib": manifest["training"]["peak_allocated_mib"],
                    "peak_reserved_mib": manifest["training"]["peak_reserved_mib"],
                    "peak_memory_note": "not logged by the external train_lora.py; not estimated",
                },
            }
            if manifest
            else {
                "manifest_run_id": None,
                "selected_epoch": selected_epoch,
                "adapter_dir": str(CKPT.relative_to(ROOT)),
                "training": None,
            }
        ),
        "label_overlap_audit": label_overlap_audit(),
        "val884_recheck": {
            "delivery_selected_epoch": selected_epoch,
            "unified_selected_epoch_by_same_rule": unified_selected,
            "selection_rule_reproduced": unified_selected == selected_epoch,
            "epochs": val_runs,
            "vlm_zero_p6_val884_norm_em": m1_reference["val884_p6_vlm_zero"],
            "caveat": "val884 is writer/group disjoint from train25 but repeated formula labels can still occur; val884 is also the E4 checkpoints' selection set.",
        },
        "epoch_progression": epoch_results,
        "comparisons_selected": comparisons,
        "groups_selected": groups,
        "m1_reference": m1_reference,
        "notes": [
            "E4-25 was trained externally by a teammate on 1,988 rows from the repository train split (25%); M3 was trained on 8,194 rows with a different random split and is not a strict nested 100% control.",
            "No 100% control arm was trained; comparisons are exploratory and descriptive.",
            "Layer A is official latex-v2-strict Norm-EM; layer B is a lexical diagnostic; SymLG is the gold-LaTeX protocol.",
            "E4 training peak VRAM was not recorded in the delivery; only the earlier smoke measurement exists separately.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with CSV_OUT.open("w", newline="", encoding="utf-8") as handle:
        fields = [
            "dataset",
            "model",
            "n",
            "layer_a",
            "layer_b",
            "symlg",
            "symlg_n",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for kind in ("e1", "e2", "e2b"):
            for label in ("e4", M3, M2):
                row = comparisons[kind]["metrics"][label]
                writer.writerow(
                    {
                        "dataset": kind,
                        "model": "E4-25" if label == "e4" else label,
                        "n": comparisons[kind]["n"],
                        **row,
                    }
                )

    if args.write_report:
        if manifest is None:
            print(
                "Delivery records are not present; skipped integration markdown report.",
                file=sys.stderr,
            )
        else:
            write_markdown(payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def pct(x: float) -> str:
    return f"{100 * x:.2f}%"


def delta_pp(x: float) -> str:
    return f"{100 * x:+.2f}"


def write_markdown(payload: dict) -> None:
    lines = [
        "# E4-25 探索性数据效率实验：整合与评测记录",
        "",
        f"生成时间：{payload['generated_at']}",
        "",
        "## 交付与整合核查",
        "",
        f"- 交付 zip SHA256：`{payload['delivery']['zip_sha256']}`；交付包共 31 个文件，checksums 清单 30 项校验全部通过；4 个 adapter 均 504 张量 / 33,030,144 参数，selected 与 epoch3 字节一致。",
        f"- 冻结输入：train25 1,988 条、val884 884 条、P6 prompt 与输入包全部 SHA 一致；训练 3 epoch / 189 步 / 1207 s，loss 有限无中断。",
        f"- 交付包选模 epoch：{payload['delivery']['selected_epoch']}；统一 runner 按相同规则复核选中 epoch：{payload['val884_recheck']['unified_selected_epoch_by_same_rule']}。",
        f"- 正式训练峰值显存未由外部脚本记录（manifest 为 null），报告不估算。",
        "",
        "## val884 复核",
        "",
        "| epoch | 统一层 A Norm-EM | delivery helper Norm-EM | SER | NED | eval_loss |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, row in payload["val884_recheck"]["epochs"].items():
        lines.append(
            f"| {key} | {pct(row['official_layer_a_norm_em'])} | "
            f"{pct(row['delivery_helper_norm_em'])} | {pct(row['official_ser'])} | "
            f"{row['official_ned']:.4f} | {row['eval_loss']:.6f} |"
        )
    lines += [
        "",
        "- 交付包 val884 用 batch=8 推理；统一 runner 用 batch=1，个别样本生成不同，最终以统一评分为准。",
        "",
    ]
    overlap = payload["label_overlap_audit"]["splits"]
    lines += [
        "## 训练公式标签重叠核查",
        "",
        f"- train25：{payload['label_overlap_audit']['train25_rows']} 条，唯一规范化标签"
        f" {payload['label_overlap_audit']['train25_unique_labels']} 个。",
        f"- val884 标签出现在 train25：{overlap['val']['train25_label_overlap_n']}/884"
        f"（{overlap['val']['train25_label_overlap_pct']:.2f}%）；官方 test 合并："
        f"{overlap['e1_all']['train25_label_overlap_n']}/3,332"
        f"（{overlap['e1_all']['train25_label_overlap_pct']:.2f}%）；E2："
        f"{overlap['e2']['train25_label_overlap_n']}/490"
        f"（{overlap['e2']['train25_label_overlap_pct']:.2f}%）；E2-B：0/210。",
        "",
        "## epoch 敏感性（层 A Norm-EM）",
        "",
        "| epoch | val884 | E1 合并 | E2 490 | E2-B 210 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for e in E4_EPOCHS:
        prog = payload["epoch_progression"][f"epoch{e}"]
        val = payload["val884_recheck"]["epochs"][f"epoch{e}"]["official_layer_a_norm_em"]
        lines.append(
            f"| {e} | {pct(val)} | {pct(prog['e1']['layer_a'])} | "
            f"{pct(prog['e2']['layer_a'])} | {pct(prog['e2b']['layer_a'])} |"
        )
    lines += [
        "",
        "注：预注册规则根据 val884 选中 epoch3；测试集上 epoch1 在 E1 与 E2-B 更高，但不得按测试集改选 checkpoint，其他 epoch 仅作敏感性分析。",
        "",
        "## E1 / E2 / E2-B（选中 epoch3）",
        "",
        "| 数据集 | 模型 | N | 层 A Norm-EM | 层 B 诊断 | SymLG ExpRate |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    names = {"e4": "E4-25", M3: "M3 LoRA（参考）", M2: "M2 零样本"}
    for kind, label_cn in (("e1", "E1"), ("e2", "E2 490"), ("e2b", "E2-B 210")):
        comp = payload["comparisons_selected"][kind]
        for label in ("e4", M3, M2):
            m = comp["metrics"][label]
            lines.append(
                f"| {label_cn} | {names[label]} | {comp['n']} | "
                f"{pct(m['layer_a'])} | {pct(m['layer_b'])} | {pct(m['symlg'])} |"
            )
    lines += ["", "配对差值（E4-25 − M3 / E4-25 − M2，95% CI）：", ""]
    for kind in ("e1", "e2", "e2b"):
        comp = payload["comparisons_selected"][kind]
        for metric in ("layer_a", "layer_b", "symlg"):
            for other, name in (("qwen3vl_lora", "M3"), ("qwen3vl_zero", "M2")):
                pair = comp["paired"][f"e4_minus_{other}_{metric}"]
                lines.append(
                    f"- {kind.upper()} {metric} E4−{name}: "
                    f"{delta_pp(pair['delta'])} pp，95% CI "
                    f"[{delta_pp(pair['ci95_low'])}, {delta_pp(pair['ci95_high'])}]"
                )
    lines += [
        "",
        "## 解释边界",
        "",
        "- E4-25 是 25% 冻结 train25 的固定 3 epoch 探索性单臂，未训练 100% 对照臂。",
        "- M3 使用 8,194 条不同随机划分训练，训练池与验证集不与 E4-25 严格嵌套，因此不能把差值直接当作因果数据效率曲线。",
        "- val884 与 train25 按 writer/group 不相交，但公式标签仍可能重复；统一 val884 与官方测试、真实照片指标分开解读。",
        "- E4-25 正式训练显存峰值未记录；上述结果只基于冻结统一 runner 与官方 SymLG 工具链。",
        "- E4-25 统一评测当日 GPU 0 被其他用户任务占用，经用户明确授权临时使用共享 GPU 1 串行运行；未终止或修改其他用户进程，E4-25 时延不用于主表效率排名。",
        "- 官方 SymLG 补充评测针对选中 epoch3；epoch1/2 仅报告层 A，未做 SymLG。",
    ]
    path = ROOT / "docs/e4/E4_25_integration_report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
