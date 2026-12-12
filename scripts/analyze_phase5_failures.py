#!/usr/bin/env python3
"""Failure attribution for the frozen E1 official-test predictions.

This is descriptive analysis only.  It does not tune prompts or thresholds on
the official test; such tuning would invalidate the test.  Any candidate fix
must be selected on val884 and then evaluated in a separately frozen run.
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from cogniverse.common.latex import analyze_latex

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
OUT = ROOT / "results" / "summary"
REPORTS = ROOT / "reports" / "phase5"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
SPLITS = ("test2014", "test2016", "test2019")
TAG_ORDER = ("fraction", "root", "superscript", "subscript", "integral_sum", "nested", "plain")
# Strict alias layer: commands that TeX/LaTeX defines as the same relation or
# arrow.  Do NOT add \ldots/\cdots here: they are different commands/glyphs
# (low ``…`` vs centered ``⋯``), even though both mean an ellipsis in context.
STRICT_ALIASES = {
    "\\to": "\\rightarrow",
    "\\le": "\\leq",
    "\\ge": "\\geq",
    "\\ne": "\\neq",
    "\\lt": "<",
    "\\gt": ">",
}


def alias_tokens(tokens: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(STRICT_ALIASES.get(token, token) for token in tokens)


def structural_tokens(tokens: tuple[str, ...]) -> tuple[str, ...]:
    """Broad structural diagnostic, NOT exact TeX equivalence.

    This additionally removes \left/\right sizing and single-token braces
    (e.g. q_{t} vs q_t).  It deliberately keeps \ldots and \cdots distinct.
    """
    result = [
        STRICT_ALIASES.get(token, token)
        for token in tokens
        if token not in {"\\left", "\\right"}
    ]
    depth = 0
    for token in result:
        depth += (token == "{") - (token == "}")
        if depth < 0:
            return tuple(result)
    if depth:
        return tuple(result)
    changed = True
    while changed:
        changed = False
        compacted = []
        index = 0
        while index < len(result):
            if (
                result[index] == "{"
                and index + 2 < len(result)
                and result[index + 1] not in {"{", "}"}
                and result[index + 2] == "}"
            ):
                compacted.append(result[index + 1])
                index += 3
                changed = True
            else:
                compacted.append(result[index])
                index += 1
        result = compacted
    return tuple(result)


def structural_match(row: dict, gold: dict) -> bool:
    gold_tokens = analyze_latex(gold["latex_target"]).tokens
    pred_tokens = analyze_latex(row["prediction"]["latex_pred"]).tokens
    return structural_tokens(pred_tokens) == structural_tokens(gold_tokens)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_gold() -> dict[str, dict]:
    gold = {}
    for split in SPLITS:
        for row in read_jsonl(ROOT / "data" / "manifests" / f"{split}.jsonl"):
            gold[row["sample_id"]] = row | {"split": split}
    return gold


def load_model(model: str) -> dict[str, dict]:
    rows = {}
    for split in SPLITS:
        run = RUNS / f"phase5-e1-{model}-{split}"
        metrics = {row["sample_id"]: row for row in read_jsonl(run / "scored" / "sample_metrics.jsonl")}
        preds = {row["sample_id"]: row for row in read_jsonl(run / "predictions.jsonl")}
        for sid, metric in metrics.items():
            rows[sid] = metric | {"prediction": preds[sid], "split": split, "model_id": model}
    return rows


def edit_ops(pred: tuple[str, ...], gold: tuple[str, ...]) -> dict:
    """Deterministic Levenshtein alignment and op counts."""
    n, m = len(pred), len(gold)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if pred[i - 1] == gold[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    ops = Counter()
    substitutions = Counter()
    i, j = n, m
    while i or j:
        if i and j and pred[i - 1] == gold[j - 1] and dp[i][j] == dp[i - 1][j - 1]:
            i, j = i - 1, j - 1
            continue
        if i and j and dp[i][j] == dp[i - 1][j - 1] + 1:
            ops["substitution"] += 1
            substitutions[f"{gold[j - 1]} -> {pred[i - 1]}"] += 1
            i, j = i - 1, j - 1
        elif i and dp[i][j] == dp[i - 1][j] + 1:
            ops["deletion"] += 1
            i -= 1
        else:
            ops["insertion"] += 1
            j -= 1
    return {"ops": dict(ops), "substitutions": dict(substitutions), "distance": dp[n][m]}


def length_bucket(n: int) -> str:
    if n < 10:
        return "short(<10)"
    if n < 20:
        return "medium(10-19)"
    if n < 30:
        return "long(20-29)"
    return "very_long(>=30)"


def main() -> None:
    gold = load_gold()
    model_rows = {model: load_model(model) for model in MODELS}
    for rows in model_rows.values():
        for row in rows.values():
            row["structural_match"] = structural_match(row, gold[row["sample_id"]])
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)

    analysis: dict = {
        "scope": "E1 official test; descriptive failure attribution only",
        "warning": "Do not tune prompts/thresholds on these test results; use val884 for development.",
        "models": {},
        "cross_model": {},
        "cases": [],
    }
    for model, rows in model_rows.items():
        by_split = {}
        all_rows = list(rows.values())
        for split in SPLITS:
            split_rows = [row for row in all_rows if row["split"] == split]
            by_split[split] = {
                "n": len(split_rows),
                "norm_em": mean(row["norm_match"] for row in split_rows),
                "structural_norm_em": mean(row["structural_match"] for row in split_rows),
                "errors": sum(not row["norm_match"] for row in split_rows),
            }
        tag_stats = {}
        for tag in TAG_ORDER:
            tagged = [
                row for row in all_rows
                if tag in gold[row["sample_id"]]["tags"]
            ]
            if tagged:
                tag_stats[tag] = {
                    "n": len(tagged),
                    "norm_em": mean(row["norm_match"] for row in tagged),
                    "structural_norm_em": mean(row["structural_match"] for row in tagged),
                    "errors": sum(not row["norm_match"] for row in tagged),
                }
        length_stats = {}
        for bucket in ("short(<10)", "medium(10-19)", "long(20-29)", "very_long(>=30)"):
            bucket_rows = [
                row for row in all_rows
                if length_bucket(int(row["target_tokens"])) == bucket
            ]
            if bucket_rows:
                length_stats[bucket] = {
                    "n": len(bucket_rows),
                    "norm_em": mean(row["norm_match"] for row in bucket_rows),
                    "structural_norm_em": mean(row["structural_match"] for row in bucket_rows),
                    "errors": sum(not row["norm_match"] for row in bucket_rows),
                }
        ops = Counter()
        substitutions = Counter()
        statuses = Counter()
        alias_only = 0
        structural_only = 0
        alias_examples = []
        structural_examples = []
        structural_ops = Counter()
        structural_substitutions = Counter()
        for row in all_rows:
            statuses[row["status"]] += 1
            if row["norm_match"]:
                continue
            gold_tokens = analyze_latex(gold[row["sample_id"]]["latex_target"]).tokens
            pred_tokens = analyze_latex(row["prediction"]["latex_pred"]).tokens
            result = edit_ops(pred_tokens, gold_tokens)
            ops.update(result["ops"])
            substitutions.update(result["substitutions"])
            if structural_tokens(pred_tokens) != structural_tokens(gold_tokens):
                structural_ops.update(result["ops"])
                structural_substitutions.update(result["substitutions"])
            if alias_tokens(pred_tokens) == alias_tokens(gold_tokens):
                alias_only += 1
                if len(alias_examples) < 10:
                    alias_examples.append({
                        "sample_id": row["sample_id"],
                        "split": row["split"],
                        "gold": gold[row["sample_id"]]["latex_target"],
                        "pred": row["prediction"]["latex_pred"],
                    })
            if structural_tokens(pred_tokens) == structural_tokens(gold_tokens):
                structural_only += 1
                if len(structural_examples) < 10:
                    structural_examples.append({
                        "sample_id": row["sample_id"],
                        "split": row["split"],
                        "gold": gold[row["sample_id"]]["latex_target"],
                        "pred": row["prediction"]["latex_pred"],
                    })
            analysis["cases"].append(
                {
                    "model_id": model,
                    "split": row["split"],
                    "sample_id": row["sample_id"],
                    "tags": gold[row["sample_id"]]["tags"],
                    "target_tokens": row["target_tokens"],
                    "status": row["status"],
                    "error_code": row["error_code"],
                    "gold": gold[row["sample_id"]]["latex_target"],
                    "pred": row["prediction"]["latex_pred"],
                    "distance": result["distance"],
                    "ops": result["ops"],
                }
            )
        analysis["models"][model] = {
            "by_split": by_split,
            "tags": tag_stats,
            "length": length_stats,
            "statuses": dict(statuses),
            "edit_ops": dict(ops),
            "top_substitutions": substitutions.most_common(25),
            "strict_alias_only_failures": alias_only,
            "strict_alias_counterfactual_norm_em": (
                mean(row["norm_match"] for row in all_rows) + alias_only / len(all_rows)
            ),
            "alias_examples": alias_examples,
            "structural_only_failures": structural_only,
            "structural_counterfactual_norm_em": (
                mean(row["norm_match"] for row in all_rows) + structural_only / len(all_rows)
            ),
            "structural_examples": structural_examples,
            "structural_edit_ops": dict(structural_ops),
            "structural_top_substitutions": structural_substitutions.most_common(25),
        }

    # Cross-model comparison by the same sample IDs.
    for left, right in (("qwen3vl_lora", "qwen3vl_zero"), ("qwen3vl_zero", "bttr"), ("qwen3vl_lora", "bttr")):
        pairs = []
        for sid, left_row in model_rows[left].items():
            right_row = model_rows[right].get(sid)
            if right_row is None:
                continue
            pairs.append((left_row["norm_match"], right_row["norm_match"]))
        analysis["cross_model"][f"{left}_vs_{right}"] = {
            "n": len(pairs),
            "both_correct": sum(a and b for a, b in pairs),
            "only_left": sum(a and not b for a, b in pairs),
            "only_right": sum(not a and b for a, b in pairs),
            "both_wrong": sum(not a and not b for a, b in pairs),
        }

    # Both-VLM-wrong hotspot distribution.
    for left, right in (("qwen3vl_lora", "qwen3vl_zero"),):
        both_wrong = []
        only_left = []
        only_right = []
        for sid, left_row in model_rows[left].items():
            right_row = model_rows[right].get(sid)
            if right_row is None:
                continue
            if not left_row["norm_match"] and not right_row["norm_match"]:
                both_wrong.append(left_row)
            elif left_row["norm_match"] and not right_row["norm_match"]:
                only_left.append(left_row)
            elif not left_row["norm_match"] and right_row["norm_match"]:
                only_right.append(left_row)
        def describe(rows):
            tags = Counter(tag for row in rows for tag in gold[row["sample_id"]]["tags"])
            lengths = Counter(length_bucket(int(row["target_tokens"])) for row in rows)
            return {
                "n": len(rows),
                "tags": dict(tags),
                "length": dict(lengths),
                "examples": [
                    {
                        "sample_id": row["sample_id"],
                        "split": row["split"],
                        "gold": gold[row["sample_id"]]["latex_target"],
                        "pred": row["prediction"]["latex_pred"],
                        "tags": gold[row["sample_id"]]["tags"],
                        "target_tokens": row["target_tokens"],
                    }
                    for row in rows[:12]
                ],
            }
        analysis["cross_model"][f"{left}_{right}_hotspots"] = {
            "both_wrong": describe(both_wrong),
            "only_lora_correct": describe(only_left),
            "only_zero_correct": describe(only_right),
        }

    # Write all error cases for manual review.
    with (REPORTS / "error_cases.csv").open("w", encoding="utf-8", newline="") as file:
        fields = [
            "model_id", "split", "sample_id", "tags", "target_tokens", "status",
            "error_code", "gold", "pred", "distance", "ops",
        ]
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for case in sorted(analysis["cases"], key=lambda row: (row["model_id"], row["split"], row["sample_id"])):
            writer.writerow({**case, "tags": "|".join(case["tags"])})

    (OUT / "error_analysis.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "models": {model: analysis["models"][model]["by_split"] for model in MODELS},
        "cross_model": analysis["cross_model"],
        "cases": len(analysis["cases"]),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
