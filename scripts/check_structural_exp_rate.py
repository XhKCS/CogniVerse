#!/usr/bin/env python3
"""Validate the official SymLG structural ExpRate artifacts.

Checks the invariants that the report relies on:

* every model/split has exactly one row;
* the manifest count matches ``data/manifests``;
* gold and prediction coverage add up;
* per-sample correctness sums to the LgEval totals;
* conversion-failure rows match the per-run failure counts.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "results" / "summary"
EXPECTED = {
    (model, split)
    for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora")
    for split in ("test2014", "test2016", "test2019")
}


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> int:
    payload = json.loads((SUMMARY / "structural_exp_rate.json").read_text())
    rows = payload["results"]
    errors: list[str] = []

    keys = {(row["model"], row["split"]) for row in rows}
    if keys != EXPECTED:
        errors.append(f"model/split rows mismatch: missing={EXPECTED - keys}, extra={keys - EXPECTED}")

    manifest_counts = {
        split: len(read_jsonl(ROOT / "data" / "manifests" / f"{split}.jsonl"))
        for _, split in EXPECTED
    }

    for row in rows:
        model, split = row["model"], row["split"]
        n = row["n_manifest"]
        if n != manifest_counts[split]:
            errors.append(f"{model}/{split}: n_manifest {n} != {manifest_counts[split]}")
        if row["official_total"] != row["n_gold_symlg"]:
            errors.append(f"{model}/{split}: official_total != n_gold_symlg")
        if row["official_total"] != row["structure_total"]:
            errors.append(f"{model}/{split}: official_total != structure_total")
        if row["n_pred_symlg"] + row["n_pred_conversion_failed"] + row["n_invalid_predictions"] != n:
            errors.append(f"{model}/{split}: prediction coverage does not add to n_manifest")
        if not 0 <= row["official_correct"] <= row["official_total"]:
            errors.append(f"{model}/{split}: official_correct out of range")
        if abs(
            row["official_exp_rate"] - row["official_correct"] / row["official_total"]
        ) > 1e-9:
            errors.append(f"{model}/{split}: official_exp_rate does not match counts")
        if abs(row["gold_coverage"] - row["n_gold_symlg"] / n) > 1e-9:
            errors.append(f"{model}/{split}: gold_coverage does not match counts")

    samples = list(
        csv.DictReader(
            (SUMMARY / "structural_exp_rate_samples.csv").open(encoding="utf-8")
        )
    )
    grouped: dict[tuple[str, str], list[dict]] = {}
    for row in samples:
        grouped.setdefault((row["model"], row["split"]), []).append(row)
    for row in rows:
        key = (row["model"], row["split"])
        group = grouped.get(key)
        if group is None:
            errors.append(f"{key}: no per-sample rows")
            continue
        if len(group) != row["n_manifest"]:
            errors.append(f"{key}: {len(group)} per-sample rows != {row['n_manifest']}")
        evaluated = sum(int(item["evaluated"]) for item in group)
        correct = sum(int(item["official_correct"]) for item in group)
        if evaluated != row["official_total"]:
            errors.append(f"{key}: evaluated {evaluated} != official_total {row['official_total']}")
        if correct != row["official_correct"]:
            errors.append(f"{key}: correct {correct} != official_correct {row['official_correct']}")

    failures = list(
        csv.DictReader(
            (SUMMARY / "structural_exp_rate_conversion_failures.csv").open(
                encoding="utf-8"
            )
        )
    )
    failure_counts = Counter((item["model"], item["split"]) for item in failures)
    for row in rows:
        key = (row["model"], row["split"])
        expected = row["n_invalid_predictions"] + row["n_pred_conversion_failed"]
        if failure_counts.get(key, 0) != expected:
            errors.append(
                f"{key}: failure rows {failure_counts.get(key, 0)} != expected {expected}"
            )

    if errors:
        print("FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print(
        f"PASS: {len(rows)} model/split rows, "
        f"{sum(row['n_manifest'] for row in rows)} per-sample rows, "
        f"{len(failures)} conversion-failure rows"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
