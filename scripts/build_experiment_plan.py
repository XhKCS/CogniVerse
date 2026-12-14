#!/usr/bin/env python3
"""Build the frozen Phase 5 experiment plan from real files on disk.

This does not run any model.  It records the artefacts and expected run IDs so
the dashboard and the eventual official-test commands share one contract.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def file_sha(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_sha(value: object) -> str:
    return sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def manifest_hash(split: str) -> str | None:
    return file_sha(DATA / "manifests" / f"{split}.jsonl")


def count_lines(path: Path) -> int:
    if not path.is_file():
        return 0
    return sum(1 for line in path.open("rb") if line.strip())


def main() -> None:
    fingerprint = json.loads((DATA / "dataset_fingerprint.json").read_text())
    adapter = ROOT / "checkpoints/qwen3vl_lora/phase4-cv-bundle/adapter_model.safetensors"
    m1_ckpt = ROOT / "checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt"
    seed7_ckpt = ROOT / "checkpoints/bttr/official-seed7/best.ckpt"
    photo_formulas = DATA / "photo_test/formulas_490.json"
    photo_platform = DATA / "photo_test/formulas.json"
    photo_fingerprint = DATA / "photo_test/fingerprint.json"

    models = {
        "M1": {
            "model_id": "bttr",
            "label": "BTTR 专用基线（本仓库 Phase 2）",
            "role": "main",
            "checkpoint": str(m1_ckpt.relative_to(ROOT)),
            "checkpoint_sha256": file_sha(m1_ckpt),
            "config": "configs/bttr.yaml",
            "config_sha256": file_sha(ROOT / "configs/bttr.yaml"),
            "photo_test_config": "configs/bttr_photo.yaml",
            "photo_test_config_sha256": file_sha(ROOT / "configs/bttr_photo.yaml"),
            "decode": {"beam_size": 10, "max_len": 200, "alpha": 1.0},
            "selection": "internal val884 Norm-EM, beam3/120; final decode beam10/200",
            "reported_internal_val_norm_em": 0.700226,
            "official_test": "NOT_RUN",
        },
        "M2": {
            "model_id": "qwen3vl_zero",
            "label": "Qwen3-VL-4B-Instruct zero-shot",
            "role": "main",
            "model_id_hf": "Qwen/Qwen3-VL-4B-Instruct",
            "model_revision": "ebb281ec70b05090aa6165b016eac8ec08e71b17",
            "config": "configs/vlm_zero.yaml",
            "config_sha256": file_sha(ROOT / "configs/vlm_zero.yaml"),
            "prompt_version": "vlm-zero-prompt-v2-p6",
            "prompt_sha256": file_sha(ROOT / "configs/vlm_zero.yaml"),
            "generation": {
                "do_sample": False,
                "max_new_tokens": 256,
                "image_min_pixels": 65536,
                "image_max_pixels": 262144,
            },
            "historical_phase3_norm_em": 0.5328,
            "historical_note": "Phase 3 val884 was P4 with image_min_pixels=1024; current P6 run is separate.",
            "official_test": "NOT_RUN",
        },
        "M3": {
            "model_id": "qwen3vl_lora",
            "label": "Qwen3-VL-4B-Instruct + teammate LoRA adapter",
            "role": "main",
            "model_revision": "ebb281ec70b05090aa6165b016eac8ec08e71b17",
            "adapter": "checkpoints/qwen3vl_lora/phase4-cv-bundle",
            "adapter_sha256": file_sha(adapter),
            "config": "configs/vlm_lora.yaml",
            "config_sha256": file_sha(ROOT / "configs/vlm_lora.yaml"),
            "prompt_version": "phase4-p6-role-v1",
            "provenance": "cv_bundle Phase 4 adapter; not trained by this repository",
            "training_split": "train 8194 / val 441 / dev 200 (random image-level split)",
            "selection": "teammate val441 ExpRate, epoch 3",
            "official_test": "EXTERNAL_ONLY (61.7% ExpRate on 3332 official test samples; not reproduced here)",
            "comparability": "official test is clean for this adapter, but our val884 is contaminated (827/884 in its training pool); no in-repo Phase 4 val metric",
        },
        "AUX_BTTR": {
            "model_id": "bttr_seed7",
            "label": "Teammate BTTR seed7 retrain (auxiliary)",
            "role": "auxiliary",
            "checkpoint": str(seed7_ckpt.relative_to(ROOT)),
            "checkpoint_sha256": file_sha(seed7_ckpt),
            "config": "configs/bttr_seed7.yaml",
            "config_sha256": file_sha(ROOT / "configs/bttr_seed7.yaml"),
            "photo_test_config": "configs/bttr_seed7.yaml",
            "photo_test_config_sha256": file_sha(ROOT / "configs/bttr_seed7.yaml"),
            "training_split": "train 8194 / val 441 (random image-level split)",
            "reported_internal_val_exp_rate": 0.5669,
            "official_test": "EXTERNAL_ONLY (0.3327/0.3182/0.2961)",
            "comparability": "not M1; not mixed into the main table",
        },
    }

    photo_manifest_count = count_lines(DATA / "manifests" / "photo_test.jsonl")
    e2b_root = DATA / "photo_test/testonly_210/data_root"
    e2b_manifest = e2b_root / "manifests/photo_test.jsonl"
    e2b_fingerprint = e2b_root / "photo_test/fingerprint.json"
    e2b_manifest_count = count_lines(e2b_manifest)
    e2b_formulas = DATA / "photo_test/testonly_210/formulas.json"
    data = {
        "dataset_fingerprint": fingerprint["sha256"],
        "dataset_fingerprint_file": file_sha(DATA / "dataset_fingerprint.json"),
        "manifest_sha256": {
            split: manifest_hash(split)
            for split in ("train", "val", "test2014", "test2016", "test2019")
        },
        "manifest_counts": {
            split: count_lines(DATA / "manifests" / f"{split}.jsonl")
            for split in ("train", "val", "test2014", "test2016", "test2019")
        },
        "photo_test": {
            "status": "READY" if photo_manifest_count else "BLOCKED_PENDING_ANNOTATION",
            "formula_catalogue": str(photo_formulas.relative_to(ROOT)),
            "formula_catalogue_sha256": file_sha(photo_formulas),
            "formula_count": 490,
            "annotation_platform_catalogue": str(photo_platform.relative_to(ROOT)),
            "annotation_platform_count": 120,
            "manifest_count": photo_manifest_count,
            "manifest_sha256": manifest_hash("photo_test") if (DATA / "manifests" / "photo_test.jsonl").is_file() else None,
            "fingerprint": file_sha(photo_fingerprint),
            "note": (
                "Main collection: 490 numbered formula prompts, 7 members x 70; import zips by number. "
                "Web annotation remains a single-photo repair tool. "
                + (
                    "490 photos imported; E2 is ready and awaits explicit CONFIRM=E2."
                    if photo_manifest_count
                    else "E2 stays blocked until the manifest exists."
                )
            ),
        },
        "photo_test_210": {
            "status": "READY" if e2b_manifest_count == 210 else "BLOCKED",
            "formula_catalogue": str(e2b_formulas.relative_to(ROOT)),
            "formula_catalogue_sha256": file_sha(e2b_formulas),
            "formula_count": 210,
            "manifest": str(e2b_manifest.relative_to(ROOT)),
            "manifest_count": e2b_manifest_count,
            "fingerprint": file_sha(e2b_fingerprint),
            "data_root": str(e2b_root.relative_to(ROOT)),
            "note": (
                "210 test-only photos (7 members x 30; official-test labels, "
                "training-disjoint). Isolated data root; the original 490-item "
                "photo_test manifest and fingerprint are unchanged."
            ),
        },
    }
    if photo_formulas.is_file():
        data["photo_test"]["formula_count"] = len(
            json.loads(photo_formulas.read_text())["formulas"]
        )

    def run_ids(prefix: str, models_to_run: tuple[str, ...]) -> list[str]:
        return [
            f"{prefix}-{model}-{split}"
            for split in ("test2014", "test2016", "test2019")
            for model in models_to_run
        ]

    e1_runs = run_ids("phase5-e1", ("bttr", "qwen3vl_zero", "qwen3vl_lora"))
    aux_runs = run_ids("phase5-aux", ("bttr_seed7",))
    e2_runs = [
        f"phase5-e2-{model}-photo_test"
        for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora")
    ]
    e2_aux_runs = ["phase5-e2-bttr_seed7-photo_test"]
    e2b_runs = [
        f"phase5-e2b-{model}-photo_test_210"
        for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora")
    ]
    e2b_done = all(
        (ROOT / "results/runs" / run_id / "scored/metrics.json").is_file()
        for run_id in e2b_runs
    )
    e5_conditions = (
        "clean",
        "blur_light",
        "blur_heavy",
        "rotate_light",
        "rotate_heavy",
        "illumination_light",
        "illumination_heavy",
    )
    e5_runs = [
        f"phase5-e5-{model}-{condition}"
        for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora")
        for condition in e5_conditions
    ]
    e5_done = all(
        (ROOT / "results/runs" / run_id / "scored/metrics.json").is_file()
        for run_id in e5_runs
    )
    experiments = [
        {
            "id": "E1",
            "priority": "P0",
            "title": "三模型官方 test 全量主实验",
            "status": "PLANNED",
            "models": ["M1", "M2", "M3"],
            "splits": ["test2014", "test2016", "test2019"],
            "runs": e1_runs,
            "note": "Frozen configs; no test-time tuning; raw predictions and run_meta retained.",
        },
        {
            "id": "E1-AUX",
            "priority": "APPENDIX",
            "title": "同伴 BTTR seed7 官方 test 对照",
            "status": "PLANNED",
            "models": ["AUX_BTTR"],
            "splits": ["test2014", "test2016", "test2019"],
            "runs": aux_runs,
            "note": "Auxiliary only; never inserted into the M1/M2/M3 main table.",
        },
        {
            "id": "E2",
            "priority": "P0",
            "title": "独立实拍 photo_test",
            "status": "READY" if photo_manifest_count else "BLOCKED",
            "models": ["M1", "M2", "M3"],
            "splits": ["photo_test"],
            "runs": e2_runs,
            "note": (
                "490 photos imported and frozen in data/manifests/photo_test.jsonl "
                "(7 members x 70); M1 uses configs/bttr_photo.yaml (binarize: always, "
                "max_width=450) so all 490 photos take the same BTTR photo path; "
                "M2/M3 use the same configs as E1 and stay RGB (no binarization). "
                "seed7 is evaluated separately in E2-AUX."
                if photo_manifest_count
                else "Blocked until the 490 numbered photos are imported and the manifest is frozen."
            ),
        },
        {
            "id": "E2-AUX",
            "priority": "APPENDIX",
            "title": "同伴 BTTR seed7 photo_test 附录",
            "status": "READY" if photo_manifest_count else "BLOCKED",
            "models": ["AUX_BTTR"],
            "splits": ["photo_test"],
            "runs": e2_aux_runs,
            "note": (
                "Appendix only; seed7 uses configs/bttr_seed7.yaml with the partner "
                "preprocessing (edge polarity, single-line height 100, global Otsu). "
                "Never inserted into the M1/M2/M3 photo_test main table."
                if photo_manifest_count
                else "Blocked until the 490 numbered photos are imported."
            ),
        },
        {
            "id": "E2-B",
            "priority": "P1",
            "title": "210 条训练公式不相交补充实拍",
            "status": "COMPLETED" if e2b_done else "READY" if e2b_manifest_count == 210 else "BLOCKED",
            "models": ["M1", "M2", "M3"],
            "splits": ["photo_test"],
            "runs": e2b_runs,
            "note": (
                "210 test-only photos (7 members x 30) in an isolated data root; "
                "formulas are disjoint from adapter train/val/dev and repository "
                "train/val. Frozen configs; no tuning on this set. Results are "
                "reported separately from the 490-item E2."
                if e2b_manifest_count == 210
                else "Blocked until the 210 photos are imported."
            ),
        },
        {
            "id": "E3",
            "priority": "P0",
            "title": "结构/长度分组与失败案例",
            "status": "PLANNED",
            "models": ["M1", "M2", "M3"],
            "splits": ["test2014", "test2016", "test2019", "photo_test"],
            "runs": ["derived-from-E1-E2"],
            "note": "Group by gold tags; fixed-seed error case sampling; human review unmarked until done.",
        },
        {
            "id": "E4",
            "priority": "P1",
            "title": "E4 exploratory: LoRA 25% + M3 reference",
            "status": "SMOKE_PASSED_EXPLORATORY",
            "models": ["M3"],
            "splits": ["test2014", "test2016", "test2019"],
            "runs": [],
            "note": (
                "User decision 2026-12-13: exploratory 25% arm only + existing "
                "external M3 as reference; no 100% arm. 25% P6 smoke passed "
                "2026-12-13; formal 25% training and test runs are not started."
            ),
        },
        {
            "id": "E5",
            "priority": "P1",
            "title": "合成退化鲁棒性",
            "status": "COMPLETED" if e5_done else "PLANNED",
            "models": ["M1", "M2", "M3"],
            "splits": ["test2019-e5-200"],
            "runs": e5_runs,
            "note": (
                "200 structure-stratified test2019 sources x 7 conditions; "
                "val-calibrated frozen transforms; M1 configs/bttr.yaml "
                "(legacy inversion), M2/M3 E1 decode; repeated measures with "
                "paired bootstrap. 21 full runs; all 21 scored; "
                "check_e5_completeness.py passed."
                if e5_done
                else "Fixed seed, same degraded images to all models; calibrate on val first."
            ),
        },
        {
            "id": "E6",
            "priority": "P2",
            "title": "LoRA rank/projector 消融",
            "status": "NOT_PLANNED",
            "models": ["M3"],
            "splits": [],
            "runs": [],
            "note": "Requires training; out of scope for this course run.",
        },
        {
            "id": "E7",
            "priority": "P2",
            "title": "8B 或额外 seed",
            "status": "NOT_PLANNED",
            "models": [],
            "splits": [],
            "runs": [],
            "note": "Out of scope; do not add unsupported numbers.",
        },
    ]

    e1_expected = [
        f"phase5-e1-{model}-{split}"
        for split in ("test2014", "test2016", "test2019")
        for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora")
    ]
    e1_done = all(
        (ROOT / "results" / "runs" / run_id / "scored" / "metrics.json").is_file()
        for run_id in e1_expected
    )
    plan = {
        "schema": "cogniverse-experiment-plan-v1",
        "created_at": datetime.now(UTC).isoformat(),
        "phase": 5,
        "status": (
            "E1_E2_E2B_E5_COMPLETE"
            if e1_done and e2b_done and e5_done
            else "E1_E2_E5_COMPLETE"
            if e1_done and e5_done
            else "E1_COMPLETE"
            if e1_done
            else "FROZEN_PENDING_TEST_CONFIRMATION"
        ),
        "official_test_started": e1_done,
        "requires_user_confirmation": True,
        "decisions": {
            "m3": "Use the teammate cv_bundle LoRA adapter as the in-project M3; do not train another LoRA.",
            "m2": "Rerun P6 zero-shot once with image_min_pixels=65536 to match the adapter image budget.",
            "photo_test": (
                "490 numbered photos imported 2026-12-12; E2 is READY but still requires explicit user confirmation before running."
                if photo_manifest_count
                else "Collect via the Web annotation platform; E2 remains BLOCKED until the export exists."
            ),
            "e2b": (
                "210 test-only photos imported 2026-12-14 into an isolated data root; "
                "logical split photo_test; original 490-item freeze untouched."
                if e2b_manifest_count == 210
                else "E2-B remains blocked until the 210 test-only photos are imported."
            ),
            "bttr_seed7": "Auxiliary appendix model only; not in the main table.",
        },
        "models": models,
        "data": data,
        "metrics": {
            "normalizer": "latex-v2-strict",
            "normalizer_history": [
                "latex-v1: original scoring, preserved in results/runs/*/scored-v1",
                "latex-v2-strict: 2026-12-10 layer-A aliases; all scores rerun",
            ],
            "primary": "norm_em",
            "secondary": [
                "raw_em",
                "ser",
                "ned",
                "render_rate",
                "failure_rate",
                "p50_ms",
                "p95_ms",
                "peak_allocated_mib",
                "params",
            ],
            "structural_exp_rate": (
                "COMPLETED for E1: official LgEval SymLG on frozen predictions; "
                "gold-LaTeX protocol; results/summary/structural_exp_rate.json; "
                "docs/report/structural_exp_rate.md"
            ),
            "bootstrap": {
                "method": "paired bootstrap percentile",
                "confidence": 0.95,
                "resamples": 2000,
                "unit": "sample_id; cluster by writer_id for photo_test",
            },
            "structural_exp_rate_results": "results/summary/structural_exp_rate.json",
        },
        "preflight_runs": [
            {
                "run_id": "phase5-vlm-zero-p6-val884",
                "model": "M2",
                "split": "val",
                "purpose": "frozen_eval",
                "note": "P6 zero-shot rerun with image_min_pixels=65536; not an official test.",
                "observed": {
                    "norm_em": 0.5282805429864253,
                    "raw_em": 0.06561085972850679,
                    "render_rate": 0.997737556561086,
                    "p50_ms": 534.3264546245337,
                    "samples": 884,
                },
            }
        ],
        "experiments": experiments,
        "execution": {
            "runner": "python -m cogniverse.evaluation.runner",
            "purpose": "frozen_eval",
            "device": "cuda:0",
            "gpu_policy": "Only GPU 0; stop the local demo workers before launching a full run.",
            "no_cherry_pick": True,
            "failure_records_required": True,
            "official_test_confirmation_required": True,
        },
        "artefacts": {
            "runs": "results/runs",
            "summary": "results/summary",
            "findings": "docs/report/experiment_findings.md",
            "dashboard": "/api/v1/experiments/dashboard and /api/v1/experiments/live",
        },
        "e5": {
            "source_split": "test2019",
            "n_sources": 200,
            "conditions": list(e5_conditions),
            "models": ["bttr", "qwen3vl_zero", "qwen3vl_lora"],
            "data_root": "data/e5",
            "run_ids": e5_runs,
            "results": "results/summary/e5_degradation_results.json",
            "report": "docs/report/e5_degradation_results.md",
            "completed_at": "2026-12-13T00:38:00+08:00",
        },
    }
    if e2b_done:
        plan["data"]["photo_test_210"]["status"] = "COMPLETED"
    plan["plan_sha256"] = json_sha(plan)
    output = ROOT / "results" / "experiment_plan.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"output": str(output), "plan_sha256": plan["plan_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
