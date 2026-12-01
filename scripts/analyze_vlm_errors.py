#!/usr/bin/env python3
"""Summarize a scored VLM run and select real error examples for the report."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from cogniverse.common.files import read_jsonl, write_json
from cogniverse.data.manifest import frozen_manifest


def tokens(value: str) -> set[str]:
    raw = set(re.findall(r"\\[a-zA-Z]+|\\[\s\S]|[^\s]", value))
    return {TOLERANT_ALIASES.get(token, token) for token in raw}


TOLERANT_ALIASES = {
    r"\rightarrow": r"\to",
    r"\leftarrow": r"\gets",
    r"\le": r"\leq",
    r"\ge": r"\geq",
    r"\dfrac": r"\frac",
}
TOLERANT_DROP = {r"\left", r"\right", r"\!", r"\,", r"\;", r"\quad", r"\qquad"}


def tolerant_tokens(value: str) -> tuple[str, ...]:
    """Diagnostic only: ignore pure formatting aliases, not the frozen metric."""
    from cogniverse.common.latex import analyze_latex

    result = []
    for token in analyze_latex(value).tokens:
        if token in TOLERANT_DROP:
            continue
        result.append(TOLERANT_ALIASES.get(token, token))
    return tuple(result)


def category(gold: str, pred: str, raw: str, status: str, error: str | None) -> str:
    if status == "timeout":
        return "timeout"
    if status == "error":
        return "error"
    if error == "EMPTY_OUTPUT":
        return "empty_output"
    if error == "EXPLANATORY_TEXT":
        return "explanatory_text"
    if error == "TRUNCATED":
        return "truncated"
    if error == "UNBALANCED_BRACES":
        return "unbalanced_braces"
    if status == "invalid":
        return "invalid_output"
    gold_tokens, pred_tokens = tokens(gold), tokens(pred)
    relations = {r"\in", r"\leq", r"\geq", r"\neq", r"=", r"<", r">", r"\subset", r"\to"}
    if gold_tokens & relations and pred_tokens & relations and gold_tokens & relations != pred_tokens & relations:
        return "relation_symbol"
    structures = {r"\frac", r"\sqrt", r"\sum", r"\int", r"\prod", r"\lim"}
    if (gold_tokens & structures) != (pred_tokens & structures):
        return "structure"
    if pred_tokens and gold_tokens:
        return "symbol_or_order"
    return "other"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--examples", type=Path, required=True)
    parser.add_argument("--max-examples", type=int, default=16)
    args = parser.parse_args()

    predictions = {row["sample_id"]: row for row in read_jsonl(args.run / "predictions.jsonl")}
    metrics = {row["sample_id"]: row for row in read_jsonl(args.run / "scored" / "sample_metrics.jsonl")}
    _, _, samples = frozen_manifest(args.data_root, "val")
    by_id = {row.sample_id: row for row in samples}

    categories = Counter()
    failures = []
    prompt_echo = 0
    wrapped = 0
    for sample_id, score in metrics.items():
        sample = by_id[sample_id]
        prediction = predictions[sample_id]
        raw = prediction["raw_output"]
        if "Transcribe the handwritten" in raw or "Return only the LaTeX" in raw:
            prompt_echo += 1
        if raw.strip().startswith(("$", "```")):
            wrapped += 1
        if score["norm_match"]:
            kind = "correct"
        elif tolerant_tokens(sample.latex_target) == tolerant_tokens(prediction["latex_pred"]):
            kind = "format_only"
        else:
            kind = category(
                sample.latex_target,
                prediction["latex_pred"],
                raw,
                score["status"],
                score["error_code"],
            )
        categories[kind] += 1
        if score["status"] != "ok" or not score["norm_match"]:
            failures.append(
                {
                    "sample_id": sample_id,
                    "category": kind,
                    "tags": sample.tags,
                    "gold": sample.latex_raw,
                    "gold_target": sample.latex_target,
                    "pred": prediction["latex_pred"],
                    "raw_output": raw,
                    "status": score["status"],
                    "error_code": score["error_code"],
                    "renderable": score["renderable"],
                    "latency_ms": prediction["latency_ms"],
                    "tokens": sample.token_count,
                    "image_path": sample.image_path,
                }
            )

    # One example per category first, then fill by token count for variety.
    selected = []
    seen_categories = set()
    for failure in sorted(failures, key=lambda row: (row["tokens"], row["sample_id"])):
        if failure["category"] not in seen_categories:
            selected.append(failure)
            seen_categories.add(failure["category"])
    for failure in sorted(failures, key=lambda row: (-row["tokens"], row["sample_id"])):
        if len(selected) >= args.max_examples:
            break
        if failure not in selected:
            selected.append(failure)
    selected = selected[: args.max_examples]

    correct = sum(1 for row in metrics.values() if row["norm_match"])
    format_only = categories.get("format_only", 0)
    summary = {
        "run": str(args.run),
        "samples": len(metrics),
        "correct": correct,
        "categories": dict(categories.most_common()),
        "prompt_echo": prompt_echo,
        "wrapped_output": wrapped,
        "failure_count": len(failures),
        "format_only_failures": format_only,
        "tolerant_norm_em_diagnostic": (correct + format_only) / len(metrics),
        "examples": selected,
    }
    write_json(args.output, summary)
    write_json(args.examples, {"examples": selected})
    print(json.dumps({key: value for key, value in summary.items() if key != "examples"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
