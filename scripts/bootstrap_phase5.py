#!/usr/bin/env python3
"""Paired bootstrap CIs for the Phase 5 E1 official-test results.

Reads only scored per-sample metrics.  Pairing is by sample_id; the same
resampled indices are used for both models in a pair.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
OUT = ROOT / "results" / "summary" / "bootstrap.json"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
SPLITS = ("test2014", "test2016", "test2019")
PAIRS = (("qwen3vl_zero", "bttr"), ("qwen3vl_lora", "bttr"), ("qwen3vl_lora", "qwen3vl_zero"))
RESAMPLES = 2000
SEED = 42


def rows(model: str, split: str) -> dict[str, dict]:
    path = RUNS / f"phase5-e1-{model}-{split}" / "scored" / "sample_metrics.jsonl"
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            result[row["sample_id"]] = row
    return result


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low, high = int(position), min(int(position) + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def bootstrap(values: list[int], rng: random.Random) -> tuple[float, float]:
    if not values:
        raise ValueError("empty bootstrap input")
    estimates = []
    n = len(values)
    for _ in range(RESAMPLES):
        estimates.append(mean(values[rng.randrange(n)] for _ in range(n)))
    return percentile(estimates, 0.025), percentile(estimates, 0.975)


def main() -> None:
    rng = random.Random(SEED)
    output = {"seed": SEED, "resamples": RESAMPLES, "unit": "sample_id", "splits": {}, "pooled": {}}
    pooled: dict[str, list[int]] = {model: [] for model in MODELS}
    for split in SPLITS:
        table = {model: rows(model, split) for model in MODELS}
        common = set.intersection(*(set(value) for value in table.values()))
        if len(common) != len(next(iter(table.values()))):
            raise ValueError(f"sample IDs differ for {split}")
        entry = {"n": len(common), "per_model": {}, "paired": {}}
        for model in MODELS:
            values = [1 if table[model][sid]["norm_match"] else 0 for sid in common]
            low, high = bootstrap(values, rng)
            entry["per_model"][model] = {
                "norm_em": mean(values),
                "ci95": [low, high],
            }
            pooled[model].extend(values)
        for left, right in PAIRS:
            diff = [
                (1 if table[left][sid]["norm_match"] else 0)
                - (1 if table[right][sid]["norm_match"] else 0)
                for sid in common
            ]
            low, high = bootstrap(diff, rng)
            entry["paired"][f"{left}_minus_{right}"] = {
                "difference": mean(diff),
                "ci95": [low, high],
            }
        output["splits"][split] = entry
    # Pooled values are already ordered by split; paired resampling by sample
    # position is valid because every split has all three models.
    for model in MODELS:
        low, high = bootstrap(pooled[model], rng)
        output["pooled"][model] = {
            "n": len(pooled[model]),
            "norm_em": mean(pooled[model]),
            "ci95": [low, high],
        }
    for left, right in PAIRS:
        # Reconstruct paired pooled differences split by split.
        diff = []
        for split in SPLITS:
            table = {model: rows(model, split) for model in MODELS}
            for sid in table[left]:
                diff.append(
                    (1 if table[left][sid]["norm_match"] else 0)
                    - (1 if table[right][sid]["norm_match"] else 0)
                )
        low, high = bootstrap(diff, rng)
        output["pooled"][f"{left}_minus_{right}"] = {
            "n": len(diff),
            "difference": mean(diff),
            "ci95": [low, high],
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
