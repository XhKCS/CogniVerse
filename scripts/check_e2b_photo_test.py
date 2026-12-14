#!/usr/bin/env python3
"""Verify coverage and frozen inputs for the three E2-B scored runs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results/runs"
DATA_ROOT = ROOT / "data/photo_test/testonly_210/data_root"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
OUT = ROOT / "reports/phase5/e2b_completeness.json"


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> None:
    manifest = read_jsonl(DATA_ROOT / "manifests/photo_test.jsonl")
    ids = {row["sample_id"] for row in manifest}
    fingerprint = json.loads(
        (DATA_ROOT / "photo_test/fingerprint.json").read_text(encoding="utf-8")
    )
    checks = {
        "manifest_rows_210": len(manifest) == 210,
        "manifest_unique_ids_210": len(ids) == 210,
        "fingerprint_count_210": fingerprint.get("count") == 210,
        "fingerprint_manifest_matches": hashlib.sha256(
            (DATA_ROOT / "manifests/photo_test.jsonl").read_bytes()
        ).hexdigest()
        == fingerprint.get("manifest_sha256"),
    }
    runs = {}
    for model in MODELS:
        run = RUNS / f"phase5-e2b-{model}-photo_test_210"
        pred_path = run / "predictions.jsonl"
        metrics_path = run / "scored/metrics.json"
        samples_path = run / "scored/sample_metrics.jsonl"
        meta_path = run / "run_meta.json"
        if not all(
            path.is_file()
            for path in (pred_path, metrics_path, samples_path, meta_path)
        ):
            runs[model] = {"status": "MISSING", "run": run.name}
            checks[f"{model}_complete"] = False
            continue
        preds = read_jsonl(pred_path)
        samples = read_jsonl(samples_path)
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        plan = meta.get("plan", {})
        pred_ids = [row.get("sample_id") for row in preds]
        sample_ids = [row.get("sample_id") for row in samples]
        good = (
            len(preds) == 210
            and len(samples) == 210
            and set(pred_ids) == ids
            and set(sample_ids) == ids
            and len(set(pred_ids)) == 210
            and len(set(sample_ids)) == 210
            and metrics.get("samples") == 210
            and plan.get("split") == "photo_test"
            and plan.get("purpose") == "frozen_eval"
            and Path(plan.get("data_root", "")).resolve() == DATA_ROOT.resolve()
            and plan.get("manifest_sha256") == fingerprint.get("manifest_sha256")
        )
        runs[model] = {
            "status": "PASS" if good else "FAIL",
            "run": run.name,
            "predictions": len(preds),
            "sample_metrics": len(samples),
            "metrics_samples": metrics.get("samples"),
            "norm_em": metrics.get("norm_em"),
            "failure_rate": metrics.get("failure_rate"),
            "data_root": plan.get("data_root"),
            "manifest_sha256": plan.get("manifest_sha256"),
        }
        checks[f"{model}_complete"] = good
    payload = {
        "schema": "cogniverse-e2b-photo-test-210-completeness-v1",
        "runs": runs,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if payload["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
