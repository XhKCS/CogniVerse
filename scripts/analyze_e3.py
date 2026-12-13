#!/usr/bin/env python3
"""Build the frozen E3 structure/length grouping and failure-review sample.

E3 is descriptive only. It reads E1/E2 scored predictions, never re-runs a
model, and never changes a prediction or a metric. The manual-review file is
pre-filled with an assistant single-reviewer *provisional* pass; it is not a
claim of two-person human review.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import html
import io
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from PIL import Image

from cogniverse.common.files import read_jsonl, write_json, write_jsonl
from cogniverse.common.latex import analyze_latex, structure as latex_structure

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
OUT = ROOT / "results" / "summary"
REPORTS = ROOT / "reports" / "phase5"
SEED = 20261213
E1_SPLITS = ("test2014", "test2016", "test2019")
E1_MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
E2_MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora", "bttr_seed7")
TAGS = ("fraction", "root", "superscript", "subscript", "integral_sum", "nested", "matrix", "plain")
PRIMARY_ORDER = ("integral_sum", "root", "fraction", "superscript", "subscript", "plain")
OLD_BINS = ("<10", "10-14", "15-19", "20-29", "30+")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_rows(path: Path) -> list[dict]:
    return list(read_jsonl(path))


def primary(tags: list[str]) -> str:
    for tag in PRIMARY_ORDER:
        if tag in tags:
            return tag
    return "plain"


def old_length_bin(count: int) -> str:
    if count < 10:
        return "<10"
    if count < 15:
        return "10-14"
    if count < 20:
        return "15-19"
    if count < 30:
        return "20-29"
    return "30+"


def train_thresholds() -> tuple[int, int, dict]:
    lengths = sorted(row["token_count"] for row in load_rows(ROOT / "data" / "manifests" / "train.jsonl"))
    low = lengths[int((len(lengths) - 1) * 1 / 3)]
    high = lengths[int((len(lengths) - 1) * 2 / 3)]
    return low, high, {"n": len(lengths), "min": lengths[0], "max": lengths[-1], "t1": low, "t2": high}


def train_length_bin(count: int, low: int, high: int) -> str:
    if count <= low:
        return f"short(<={low})"
    if count <= high:
        return f"medium({low + 1}-{high})"
    return f"long(>={high + 1})"


def load_e1() -> tuple[dict[str, dict], dict[str, dict[str, dict]]]:
    gold = {}
    for split in E1_SPLITS:
        for row in load_rows(ROOT / "data" / "manifests" / f"{split}.jsonl"):
            gold[row["sample_id"]] = row | {"split": split}
    models = {}
    for model in E1_MODELS:
        rows = {}
        for split in E1_SPLITS:
            run = RUNS / f"phase5-e1-{model}-{split}"
            metrics = {row["sample_id"]: row for row in load_rows(run / "scored" / "sample_metrics.jsonl")}
            preds = {row["sample_id"]: row for row in load_rows(run / "predictions.jsonl")}
            for sid, metric in metrics.items():
                rows[sid] = {"metric": metric, "pred": preds[sid], "gold": gold[sid], "split": split}
        if set(rows) != set(gold):
            raise SystemExit(f"E1 {model}: coverage mismatch")
        models[model] = rows
    return gold, models


def load_e2() -> tuple[dict[str, dict], dict[str, dict[str, dict]]]:
    gold = {row["sample_id"]: row for row in load_rows(ROOT / "data" / "manifests" / "photo_test.jsonl")}
    formulas = {row["number"]: row for row in load_json(ROOT / "data" / "photo_test" / "formulas_490.json")["formulas"]}
    for sid, row in gold.items():
        number = int(sid.rsplit("_", 1)[-1])
        row["category"] = formulas[number]["category"]
    models = {}
    for model in E2_MODELS:
        run = RUNS / f"phase5-e2-{model}-photo_test"
        metrics = {row["sample_id"]: row for row in load_rows(run / "scored" / "sample_metrics.jsonl")}
        preds = {row["sample_id"]: row for row in load_rows(run / "predictions.jsonl")}
        if set(metrics) != set(gold):
            raise SystemExit(f"E2 {model}: coverage mismatch")
        models[model] = {
            sid: {"metric": metrics[sid], "pred": preds[sid], "gold": gold[sid], "split": "photo_test"}
            for sid in gold
        }
    return gold, models


def aggregate(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0, "norm_em": 0.0, "raw_em": 0.0, "ser": 0.0, "ned": 0.0, "render_rate": 0.0, "failure_rate": 0.0}
    target = sum(row["metric"]["target_tokens"] for row in rows)
    return {
        "n": n,
        "norm_em": mean(bool(row["metric"]["norm_match"]) for row in rows),
        "raw_em": mean(bool(row["metric"]["raw_match"]) for row in rows),
        "ser": sum(row["metric"]["symbol_edits"] for row in rows) / target if target else 0.0,
        "ned": mean(row["metric"]["normalized_edit"] for row in rows),
        "render_rate": mean(bool(row["metric"]["renderable"]) for row in rows),
        "failure_rate": mean(row["metric"]["status"] != "ok" for row in rows),
    }


def group_rows(rows: list[dict], corpus: str, split: str, model: str, low: int, high: int) -> list[dict]:
    output = []

    def add(group_type: str, group: str, selected: list[dict]) -> None:
        output.append({"corpus": corpus, "split": split, "model": model, "group_type": group_type, "group": group, **aggregate(selected)})

    add("all", "all", rows)
    for tag in TAGS:
        selected = [row for row in rows if tag in row["gold"]["tags"]]
        if selected:
            add("tag", tag, selected)
    for family in PRIMARY_ORDER:
        selected = [row for row in rows if primary(row["gold"]["tags"]) == family]
        if selected:
            add("primary", family, selected)
    for label in (f"short(<={low})", f"medium({low + 1}-{high})", f"long(>={high + 1})"):
        selected = [row for row in rows if train_length_bin(row["metric"]["target_tokens"], low, high) == label]
        if selected:
            add("length_train", label, selected)
    for label in OLD_BINS:
        selected = [row for row in rows if old_length_bin(row["metric"]["target_tokens"]) == label]
        if selected:
            add("length_abs", label, selected)
    if corpus == "E2":
        for writer in sorted({row["gold"].get("writer_id") for row in rows if row["gold"].get("writer_id")}):
            add("writer", writer, [row for row in rows if row["gold"].get("writer_id") == writer])
        for category in sorted({row["gold"].get("category") for row in rows if row["gold"].get("category")}):
            add("category", category, [row for row in rows if row["gold"].get("category") == category])
    return output


def edit_ops(gold: tuple[str, ...], pred: tuple[str, ...]) -> dict:
    """Levenshtein alignment with gold as rows and pred as columns."""
    n, m = len(gold), len(pred)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            dp[i][j] = min(
                dp[i - 1][j] + 1,
                dp[i][j - 1] + 1,
                dp[i - 1][j - 1] + (gold[i - 1] != pred[j - 1]),
            )
    counts = Counter()
    substitutions = Counter()
    i, j = n, m
    while i or j:
        if i and j and gold[i - 1] == pred[j - 1] and dp[i][j] == dp[i - 1][j - 1]:
            i, j = i - 1, j - 1
        elif i and j and dp[i][j] == dp[i - 1][j - 1] + 1:
            counts["substitution"] += 1
            substitutions[f"{gold[i - 1]} -> {pred[j - 1]}"] += 1
            i, j = i - 1, j - 1
        elif i and dp[i][j] == dp[i - 1][j] + 1:
            counts["missing"] += 1
            i -= 1
        else:
            counts["extra"] += 1
            j -= 1
    return {"distance": dp[n][m], "ops": dict(counts), "substitutions": dict(substitutions)}


def brace_depth(tokens: tuple[str, ...]) -> int:
    depth = maximum = 0
    for token in tokens:
        depth += (token == "{") - (token == "}")
        maximum = max(maximum, depth)
    return maximum


def classify(row: dict) -> dict:
    metric = row["metric"]
    gold = analyze_latex(row["gold"]["latex_target"]).tokens
    pred = analyze_latex(row["pred"]["latex_pred"]).tokens
    result = edit_ops(gold, pred)
    types = set()
    if metric["status"] != "ok":
        types.add("invalid_truncated")
    if result["ops"].get("substitution"):
        types.add("substitution")
    if result["ops"].get("missing"):
        types.add("missing")
    if result["ops"].get("extra"):
        types.add("extra")
    gold_tags = set(row["gold"]["tags"])
    pred_tags = set(latex_structure(pred))
    structure_bad = (
        gold.count("{") != pred.count("{")
        or gold.count("}") != pred.count("}")
        or brace_depth(gold) != brace_depth(pred)
        or gold_tags != pred_tags
    )
    if structure_bad:
        types.add("structure")
    script_bad = gold.count("^") != pred.count("^") or gold.count("_") != pred.count("_")
    denominator_bad = ("fraction" in gold_tags or "root" in gold_tags) and structure_bad
    simplification = (
        bool(gold)
        and bool(pred)
        and len(pred) < len(gold)
        and ("=" in gold or "\\le" in gold or "\\ge" in gold)
        and "=" not in pred
    )
    if not types and not metric["norm_match"]:
        types.add("other")
    return {
        "distance": result["distance"],
        "ops": result["ops"],
        "substitutions": result["substitutions"],
        "auto_types": sorted(types),
        "script_attachment_candidate": script_bad,
        "denominator_scope_candidate": denominator_bad,
        "simplification_candidate": simplification,
    }


def allocate(total: int, counts: dict[str, int]) -> dict[str, int]:
    keys = [key for key, value in counts.items() if value]
    denominator = sum(counts.values())
    if not denominator:
        return {}
    exact = {key: total * counts[key] / denominator for key in keys}
    result = {key: int(exact[key]) for key in keys}
    for key in sorted(keys, key=lambda k: (-(exact[k] - result[k]), k))[: total - sum(result.values())]:
        result[key] += 1
    return result


def hashed_order(items: list[dict], key: str, salt: str) -> list[dict]:
    return sorted(items, key=lambda row: hashlib.sha256(f"{SEED}:{salt}:{row[key]}".encode()).hexdigest())


def pick_e1_errors(rows: list[dict], model: str, count: int = 10) -> list[dict]:
    errors = [row for row in rows.values() if not row["metric"]["norm_match"]]
    picked: list[dict] = []
    used = set()
    # one per split first, so E3 does not accidentally miss a test year
    for split in E1_SPLITS:
        candidates = hashed_order([row for row in errors if row["split"] == split], "metric", f"{model}:{split}")
        for row in candidates:
            sid = row["metric"]["sample_id"]
            if sid not in used:
                picked.append(row)
                used.add(sid)
                break
    remaining = [row for row in errors if row["metric"]["sample_id"] not in used]
    quotas = allocate(count - len(picked), dict(Counter(primary(row["gold"]["tags"]) for row in remaining)))
    for family, quota in quotas.items():
        candidates = hashed_order([row for row in remaining if primary(row["gold"]["tags"]) == family], "metric", f"{model}:{family}")
        for row in candidates:
            if quota <= 0:
                break
            sid = row["metric"]["sample_id"]
            if sid in used:
                continue
            picked.append(row)
            used.add(sid)
            quota -= 1
    return picked[:count]


def pick_e2_errors(rows: list[dict], model: str, count: int = 10) -> list[dict]:
    errors = [row for row in rows.values() if not row["metric"]["norm_match"]]
    picked: list[dict] = []
    used = set()
    # one per writer first
    for writer in sorted({row["gold"].get("writer_id") for row in errors}):
        candidates = hashed_order([row for row in errors if row["gold"].get("writer_id") == writer], "metric", f"{model}:{writer}")
        for row in candidates:
            sid = row["metric"]["sample_id"]
            if sid not in used:
                picked.append(row)
                used.add(sid)
                break
    remaining = [row for row in errors if row["metric"]["sample_id"] not in used]
    for row in hashed_order(remaining, "metric", f"{model}:fill"):
        if len(picked) >= count:
            break
        picked.append(row)
    return picked[:count]


def pick_cross(models: dict[str, dict[str, dict]]) -> list[dict]:
    ids = sorted(models["bttr"])
    buckets: dict[str, list[str]] = {
        "both_vlm_wrong": [],
        "only_lora_correct": [],
        "only_zero_correct": [],
        "both_vlm_correct": [],
        "m1_correct_both_vlm_wrong": [],
    }
    for sid in ids:
        m1 = models["bttr"][sid]["metric"]["norm_match"]
        m2 = models["qwen3vl_zero"][sid]["metric"]["norm_match"]
        m3 = models["qwen3vl_lora"][sid]["metric"]["norm_match"]
        if not m2 and not m3:
            buckets["both_vlm_wrong"].append(sid)
            if m1:
                buckets["m1_correct_both_vlm_wrong"].append(sid)
        elif m3 and not m2:
            buckets["only_lora_correct"].append(sid)
        elif m2 and not m3:
            buckets["only_zero_correct"].append(sid)
        elif m2 and m3:
            buckets["both_vlm_correct"].append(sid)
    chosen = []
    for bucket, sids in buckets.items():
        sids = sorted(sids, key=lambda sid: hashlib.sha256(f"{SEED}:{bucket}:{sid}".encode()).hexdigest())
        for sid in sids[:4]:
            chosen.append({"bucket": bucket, "sample_id": sid})
    return chosen


def write_group_csv(rows: list[dict]) -> None:
    fields = ["corpus", "split", "model", "group_type", "group", "n", "norm_em", "raw_em", "ser", "ned", "render_rate", "failure_rate"]
    with (OUT / "e3_group_metrics.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def image_data_uri(path: Path) -> str:
    with Image.open(path) as image:
        image.thumbnail((480, 180))
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    low, high, thresholds = train_thresholds()
    _, e1 = load_e1()
    _, e2 = load_e2()

    group_metrics = []
    error_rows = []
    for model in E1_MODELS:
        for split in (*E1_SPLITS, "merged"):
            selected = list(e1[model].values()) if split == "merged" else [row for row in e1[model].values() if row["split"] == split]
            group_metrics.extend(group_rows(selected, "E1", split, model, low, high))
    for model in E2_MODELS:
        group_metrics.extend(group_rows(list(e2[model].values()), "E2", "photo_test", model, low, high))

    for model in E1_MODELS:
        for row in e1[model].values():
            if row["metric"]["norm_match"]:
                continue
            classified = classify(row)
            error_rows.append({
                "corpus": "E1",
                "split": row["split"],
                "model": model,
                "sample_id": row["metric"]["sample_id"],
                "writer_id": "",
                "category": "",
                "tags": "|".join(row["gold"]["tags"]),
                "target_tokens": row["metric"]["target_tokens"],
                "status": row["metric"]["status"],
                "error_code": row["metric"]["error_code"] or "",
                "gold": row["gold"]["latex_target"],
                "pred": row["pred"]["latex_pred"],
                "distance": classified["distance"],
                "ops": json.dumps(classified["ops"], ensure_ascii=False),
                "auto_types": "|".join(classified["auto_types"]),
                "script_attachment_candidate": int(classified["script_attachment_candidate"]),
                "denominator_scope_candidate": int(classified["denominator_scope_candidate"]),
                "simplification_candidate": int(classified["simplification_candidate"]),
            })
    for model in E2_MODELS:
        for row in e2[model].values():
            if row["metric"]["norm_match"]:
                continue
            classified = classify(row)
            error_rows.append({
                "corpus": "E2",
                "split": "photo_test",
                "model": model,
                "sample_id": row["metric"]["sample_id"],
                "writer_id": row["gold"].get("writer_id") or "",
                "category": row["gold"].get("category") or "",
                "tags": "|".join(row["gold"]["tags"]),
                "target_tokens": row["metric"]["target_tokens"],
                "status": row["metric"]["status"],
                "error_code": row["metric"]["error_code"] or "",
                "gold": row["gold"]["latex_target"],
                "pred": row["pred"]["latex_pred"],
                "distance": classified["distance"],
                "ops": json.dumps(classified["ops"], ensure_ascii=False),
                "auto_types": "|".join(classified["auto_types"]),
                "script_attachment_candidate": int(classified["script_attachment_candidate"]),
                "denominator_scope_candidate": int(classified["denominator_scope_candidate"]),
                "simplification_candidate": int(classified["simplification_candidate"]),
            })

    samples = []
    for model in E1_MODELS:
        for row in pick_e1_errors(e1[model], model):
            classified = classify(row)
            samples.append({
                "subset": "e1_error_sample",
                "model": model,
                "corpus": "E1",
                "split": row["split"],
                "sample_id": row["metric"]["sample_id"],
                "writer_id": "",
                "category": "",
                "tags": "|".join(row["gold"]["tags"]),
                "target_tokens": row["metric"]["target_tokens"],
                "gold": row["gold"]["latex_target"],
                "pred": row["pred"]["latex_pred"],
                "m1_pred": e1["bttr"][row["metric"]["sample_id"]]["pred"]["latex_pred"],
                "m2_pred": e1["qwen3vl_zero"][row["metric"]["sample_id"]]["pred"]["latex_pred"],
                "m3_pred": e1["qwen3vl_lora"][row["metric"]["sample_id"]]["pred"]["latex_pred"],
                "auto_types": "|".join(classified["auto_types"]),
                "auto_script": int(classified["script_attachment_candidate"]),
                "auto_denominator": int(classified["denominator_scope_candidate"]),
                "auto_simplification": int(classified["simplification_candidate"]),
            })
    for model in E2_MODELS:
        for row in pick_e2_errors(e2[model], model):
            classified = classify(row)
            samples.append({
                "subset": "e2_error_sample",
                "model": model,
                "corpus": "E2",
                "split": "photo_test",
                "sample_id": row["metric"]["sample_id"],
                "writer_id": row["gold"].get("writer_id") or "",
                "category": row["gold"].get("category") or "",
                "tags": "|".join(row["gold"]["tags"]),
                "target_tokens": row["metric"]["target_tokens"],
                "gold": row["gold"]["latex_target"],
                "pred": row["pred"]["latex_pred"],
                "m1_pred": e2["bttr"][row["metric"]["sample_id"]]["pred"]["latex_pred"],
                "m2_pred": e2["qwen3vl_zero"][row["metric"]["sample_id"]]["pred"]["latex_pred"],
                "m3_pred": e2["qwen3vl_lora"][row["metric"]["sample_id"]]["pred"]["latex_pred"],
                "auto_types": "|".join(classified["auto_types"]),
                "auto_script": int(classified["script_attachment_candidate"]),
                "auto_denominator": int(classified["denominator_scope_candidate"]),
                "auto_simplification": int(classified["simplification_candidate"]),
            })

    # 20 cross-model cases: 4 per bucket, E1 predictions shown side by side.
    for item in pick_cross(e1):
        sid = item["sample_id"]
        row = e1["bttr"][sid]
        samples.append({
            "subset": "e1_cross_model",
            "model": "cross_model",
            "corpus": "E1",
            "split": row["split"],
            "sample_id": sid,
            "writer_id": "",
            "category": "",
            "tags": "|".join(row["gold"]["tags"]),
            "target_tokens": row["metric"]["target_tokens"],
            "gold": row["gold"]["latex_target"],
            "pred": "",
            "m1_pred": e1["bttr"][sid]["pred"]["latex_pred"],
            "m2_pred": e1["qwen3vl_zero"][sid]["pred"]["latex_pred"],
            "m3_pred": e1["qwen3vl_lora"][sid]["pred"]["latex_pred"],
            "bucket": item["bucket"],
            "auto_types": "",
            "auto_script": 0,
            "auto_denominator": 0,
            "auto_simplification": 0,
        })

    # E2 correct-data QA: two correct samples per writer.
    for writer in sorted({row["gold"].get("writer_id") for row in e2["bttr"].values()}):
        correct = [row for row in e2["bttr"].values() if row["gold"].get("writer_id") == writer and row["metric"]["norm_match"]]
        correct = hashed_order(correct, "metric", f"qa:{writer}")
        for row in correct[:2]:
            sid = row["metric"]["sample_id"]
            samples.append({
                "subset": "e2_correct_qa",
                "model": "data_qa",
                "corpus": "E2",
                "split": "photo_test",
                "sample_id": sid,
                "writer_id": writer,
                "category": row["gold"].get("category") or "",
                "tags": "|".join(row["gold"]["tags"]),
                "target_tokens": row["metric"]["target_tokens"],
                "gold": row["gold"]["latex_target"],
                "pred": "",
                "m1_pred": e2["bttr"][sid]["pred"]["latex_pred"],
                "m2_pred": e2["qwen3vl_zero"][sid]["pred"]["latex_pred"],
                "m3_pred": e2["qwen3vl_lora"][sid]["pred"]["latex_pred"],
                "auto_types": "",
                "auto_script": 0,
                "auto_denominator": 0,
                "auto_simplification": 0,
            })

    # Fixed order and stable IDs.
    samples.sort(key=lambda row: (row["subset"], row["corpus"], row["model"], row["sample_id"]))
    decisions_path = REPORTS / "e3_review_decisions.json"
    decisions = json.loads(decisions_path.read_text()) if decisions_path.is_file() else {}
    data_issue_map = decisions.get("data_issue_by_review_id", {})
    for index, row in enumerate(samples, 1):
        row.setdefault("bucket", "")
        row["review_id"] = f"e3-{index:04d}"
        row["review_mode"] = "assistant_single_provisional"
        row["reviewer1"] = "assistant"
        row["reviewer2"] = ""
        row["review_status"] = "provisional"
        row["review_error_types"] = row["auto_types"] if row["subset"].endswith("error_sample") else ""
        row["review_simplification_or_correction"] = (
            "candidate" if row["auto_simplification"] else "not_observed"
        ) if row["subset"].endswith("error_sample") else ""
        row["review_script_attachment"] = (
            "candidate" if row["auto_script"] else "not_observed"
        ) if row["subset"].endswith("error_sample") else ""
        row["review_denominator_scope"] = (
            "candidate" if row["auto_denominator"] else "not_observed"
        ) if row["subset"].endswith("error_sample") else ""
        row["data_issue"] = "pending" if row["subset"] == "e2_correct_qa" else ""
        if row["review_id"] in data_issue_map:
            row["data_issue"] = data_issue_map[row["review_id"]]
        row["notes"] = ""

    review_fields = [
        "review_id", "subset", "model", "corpus", "split", "sample_id", "writer_id", "category",
        "tags", "target_tokens", "gold", "pred", "m1_pred", "m2_pred", "m3_pred",
        "bucket", "auto_types", "auto_script", "auto_denominator", "auto_simplification",
        "review_mode", "reviewer1", "reviewer2", "review_status",
        "review_error_types", "review_simplification_or_correction",
        "review_script_attachment", "review_denominator_scope", "data_issue", "notes",
    ]
    with (REPORTS / "e3_manual_review.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=review_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(samples)

    auto_fields = [
        "corpus", "split", "model", "sample_id", "writer_id", "category", "tags", "target_tokens",
        "status", "error_code", "gold", "pred", "distance", "ops", "auto_types",
        "script_attachment_candidate", "denominator_scope_candidate", "simplification_candidate",
    ]
    with (REPORTS / "e3_error_auto.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=auto_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(error_rows)

    write_group_csv(group_metrics)
    write_json(OUT / "e3_group_metrics.json", {
        "scope": "E3 descriptive grouping; no model inference; no test tuning",
        "seed": SEED,
        "train_length_thresholds": thresholds,
        "tags": list(TAGS),
        "primary_priority": list(PRIMARY_ORDER),
        "groups": group_metrics,
        "error_cases": len(error_rows),
        "review_sample": len(samples),
        "review_counts": dict(Counter(row["subset"] for row in samples)),
        "review_mode": "assistant_single_provisional; second reviewer pending",
    })
    write_json(OUT / "e3_review_summary.json", {
        "review_mode": decisions.get("review_mode", "assistant_single_provisional"),
        "human_reviewed": bool(decisions.get("human_reviewed", False)),
        "two_person_reviewed": bool(decisions.get("two_person_reviewed", False)),
        "reviewer1": decisions.get("reviewer1", ""),
        "reviewer2": decisions.get("reviewer2", "pending"),
        "review_status": decisions.get("review_status", "provisional"),
        "n": len(samples),
        "counts": dict(Counter(row["subset"] for row in samples)),
        "models": dict(Counter(row["model"] for row in samples)),
        "auto_types": dict(Counter(t for row in samples for t in row["auto_types"].split("|") if t)),
        "data_issue_pending": sum(row["data_issue"] == "pending" for row in samples),
        "data_issue_counts": dict(Counter(row["data_issue"] for row in samples)),
        "reviewed": decisions.get("reviewed", 0),
        "completed_at": decisions.get("completed_at"),
    })

    # Review packet: image, gold, predictions and provisional labels.
    cards = []
    for row in samples:
        manifest = e2["bttr"][row["sample_id"]]["gold"] if row["corpus"] == "E2" else e1["bttr"][row["sample_id"]]["gold"]
        image_path = ROOT / "data" / manifest["image_path"]
        uri = image_data_uri(image_path)
        preds = f"<div class='pred'><b>M1</b> <code>{html.escape(row['m1_pred'])}</code></div>"
        preds += f"<div class='pred'><b>M2</b> <code>{html.escape(row['m2_pred'])}</code></div>"
        preds += f"<div class='pred'><b>M3</b> <code>{html.escape(row['m3_pred'])}</code></div>"
        if row["pred"]:
            preds = f"<div class='pred'><b>review model: {html.escape(row['model'])}</b> <code>{html.escape(row['pred'])}</code></div>" + preds
        cards.append(f"""
        <article>
          <header><b>{html.escape(row['review_id'])}</b> · {html.escape(row['subset'])} · {html.escape(row['corpus'])}/{html.escape(row['split'])} · {html.escape(row['model'])} · {html.escape(row['sample_id'])}</header>
          <img src="{uri}" alt="{html.escape(row['sample_id'])}">
          <div class="meta">tags: {html.escape(row['tags'])} · tokens: {row['target_tokens']} · auto: {html.escape(row['auto_types'])}</div>
          <div class="gold"><b>Gold</b> <code>{html.escape(row['gold'])}</code></div>
          {preds}
          <div class="review">Review: error_types=<u>__________</u> · simplify/correct=<u>____</u> · script=<u>____</u> · denominator=<u>____</u> · data_issue=<u>____</u> · notes=<u>________________</u></div>
        </article>""")
    packet = """<!doctype html><meta charset="utf-8"><title>E3 review packet</title>
<style>
body{font:14px system-ui,sans-serif;margin:24px;background:#f6f7f9;color:#191919}
h1{font-size:20px} .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:14px}
article{background:white;border:1px solid #d9dee6;border-radius:8px;padding:12px}
header{font-size:12px;color:#555;margin-bottom:8px} img{max-width:100%;max-height:180px;display:block;margin:6px 0;background:#fff}
code{font-family:ui-monospace,monospace;font-size:12px;word-break:break-word} .meta{font-size:12px;color:#666;margin:6px 0}
.gold,.pred{margin:4px 0}.review{margin-top:8px;padding-top:8px;border-top:1px solid #eee;font-size:12px;color:#444}
</style><h1>E3 review packet</h1>
<p>固定 seed=20261213；这是 assistant 单人 provisional 复核包，不是双人人工复核。每例请填写 error_types、simplify/correct、script、denominator、data_issue、notes。</p>
<div class="grid">""" + "\n".join(cards) + "</div>"
    (REPORTS / "e3_review_packet.html").write_text(packet, encoding="utf-8")
    print(json.dumps({"group_rows": len(group_metrics), "errors": len(error_rows), "review": len(samples), "thresholds": thresholds}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
