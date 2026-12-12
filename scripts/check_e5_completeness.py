#!/usr/bin/env python3
"""Verify E5 data and run completeness without touching model artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cogniverse.common.files import read_jsonl

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
CONDITIONS = (
    "clean",
    "blur_light",
    "blur_heavy",
    "rotate_light",
    "rotate_heavy",
    "illumination_light",
    "illumination_heavy",
)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=200)
    args = parser.parse_args()
    selected = list(read_jsonl(ROOT / "data" / "e5" / "selected.jsonl"))
    ids = [row["sample_id"] for row in selected]
    if len(ids) != args.n or len(set(ids)) != args.n:
        raise SystemExit(f"E5 selection has {len(ids)} rows / {len(set(ids))} unique IDs")
    problems = []
    for condition in CONDITIONS:
        root = ROOT / "data" / "e5" / condition
        manifest = list(read_jsonl(root / "manifests" / "test2019.jsonl"))
        if [row["sample_id"] for row in manifest] != ids:
            problems.append(f"{condition}: manifest IDs differ from selection")
        if (root / "dataset_fingerprint.json").is_file():
            fingerprint = read_json(root / "dataset_fingerprint.json")
            if fingerprint.get("count") != args.n:
                problems.append(f"{condition}: fingerprint count mismatch")
        else:
            problems.append(f"{condition}: missing dataset_fingerprint.json")
    for model in MODELS:
        for condition in CONDITIONS:
            run = ROOT / "results" / "runs" / f"phase5-e5-{model}-{condition}"
            metrics_path = run / "scored" / "metrics.json"
            if not metrics_path.is_file():
                problems.append(f"{model}/{condition}: not scored")
                continue
            metrics = read_json(metrics_path)
            predictions = list(read_jsonl(run / "predictions.jsonl"))
            sample_metrics = list(read_jsonl(run / "scored" / "sample_metrics.jsonl"))
            if metrics.get("samples") != args.n:
                problems.append(f"{model}/{condition}: metrics samples != {args.n}")
            if [row["sample_id"] for row in predictions] != ids:
                problems.append(f"{model}/{condition}: prediction order/coverage differs")
            if [row["sample_id"] for row in sample_metrics] != ids:
                problems.append(f"{model}/{condition}: sample_metrics order/coverage differs")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(
        f"E5 complete: {len(MODELS)} models x {len(CONDITIONS)} conditions x {args.n} samples; "
        f"{len(CONDITIONS) * args.n} source-condition pairs."
    )


if __name__ == "__main__":
    main()
