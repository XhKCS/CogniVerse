#!/usr/bin/env python3
"""Supplementary gold-LaTeX SymLG evaluation for frozen E4-25 predictions.

CPU-only: reads frozen unified-runner predictions and reuses the official
CROHME converter and LgEval helper functions from
``scripts/evaluate_structural_exp_rate.py``.  No inference, no tuning and no
change to the E1/E2/E2-B main protocols.

Active dataset key: E4-25 epoch3 (selected) on E1 test2014/2016/2019,
E2 (490 photos) and E2-B (210 test-only photos).
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import evaluate_structural_exp_rate as base  # noqa: E402

WORK = ROOT / ".cache/phase5/structural-exp-e4-25"
SUMMARY = ROOT / "results/summary"
REPORT = ROOT / "reports/phase5/e4_25_symlg.md"
LOG_PATH = ROOT / "reports/phase5/e4_25_symlg.log"
E1_SPLITS = ("test2014", "test2016", "test2019")
E2_MANIFEST = ROOT / "data/manifests/photo_test.jsonl"
E2B_MANIFEST = (
    ROOT / "data/photo_test/testonly_210/data_root/manifests/photo_test.jsonl"
)


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def e1_samples() -> dict[str, tuple[str, base.Sample]]:
    samples: dict[str, tuple[str, base.Sample]] = {}
    for split in E1_SPLITS:
        manifest = base.load_manifest(split)
        for sid, sample in manifest.items():
            samples[sid] = (split, sample)
    return samples


def photo_samples(manifest_path: Path) -> dict[str, base.Sample]:
    samples: dict[str, base.Sample] = {}
    for row in read_jsonl(manifest_path):
        sid = row["sample_id"]
        raw_gold = (row.get("latex_raw") or row.get("latex_target") or "").strip()
        gold = base.symbol_token_string(raw_gold)
        if gold is None:
            raise ValueError(f"{sid}: gold LaTeX failed tokenization")
        samples[sid] = base.Sample(
            sample_id=sid,
            split="photo_test",
            gold_latex=gold,
            tags=list(row.get("tags") or []),
        )
    return samples


def run_dataset(
    *,
    key: str,
    dataset_name: str,
    model_tag: str,
    model_label: str,
    samples: dict[str, base.Sample],
    run_ids: list[tuple[str, Path]],  # (run_tag, run_dir)
    gold_lg: Path,
    n_gold: int,
    env: dict[str, str],
    failures: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Convert and evaluate predictions for one dataset and selected epoch."""
    results: list[dict] = []
    per_sample_rows: list[dict] = []
    for tag, run_dir in run_ids:
        pred_path = run_dir / "predictions.jsonl"
        preds = {row["sample_id"]: row for row in read_jsonl(pred_path)}
        missing = sorted(set(samples) - set(preds))
        if missing:
            raise RuntimeError(f"{tag}: {len(missing)} missing predictions")
        valid_texts: dict[str, str] = {}
        invalid_ids: list[str] = []
        for sid in samples:
            pred = preds[sid]
            text = base.symbol_token_string(pred.get("raw_output") or "")
            if pred.get("status") == "ok" and text:
                valid_texts[sid] = text
            else:
                invalid_ids.append(sid)
        conv_tag = f"e4-{key}-{tag}"
        tex_dir = WORK / "tex/pred" / conv_tag
        out_dir = WORK / "lg/pred" / conv_tag
        base.write_tex_inputs(tex_dir, valid_texts)
        conv = base.convert_directory(
            tag=conv_tag,
            tex_dir=tex_dir,
            lg_dir=out_dir,
            work_root=WORK,
            env=env,
            jobs=8,
            timeout=900,
        )
        for sid in conv["missing"]:
            failures.append(
                {"model": model_tag, "dataset": key, "sample_id": sid, "reason": "tex2symlg_no_output"}
            )
        for sid in invalid_ids:
            failures.append(
                {"model": model_tag, "dataset": key, "sample_id": sid, "reason": "invalid_prediction_status"}
            )
        evaluated = base.run_evaluate(
            model=tag,
            split=key,
            pred_dir=out_dir,
            gold_dir=gold_lg,
            work_root=WORK,
            env=env,
        )
        correct_map = evaluated["per_sample"]
        total = int(evaluated["official_total"])
        s_total = int(evaluated["structure_total"])
        row = {
            "model": model_tag,
            "model_label": model_label,
            "dataset": key,
            "split": dataset_name,
            "n_manifest": len(samples),
            "n_gold_symlg": n_gold,
            "n_valid_predictions": len(valid_texts),
            "n_invalid_predictions": len(invalid_ids),
            "n_pred_symlg": int(conv["converted"]),
            "n_pred_conversion_failed": len(conv["missing"]),
            "official_exp_rate": evaluated["official_correct"] / total if total else 0.0,
            "official_correct": evaluated["official_correct"],
            "official_total": total,
            "structure_rate": evaluated["structure_correct"] / s_total if s_total else 0.0,
            "structure_correct": evaluated["structure_correct"],
            "structure_total": s_total,
            "gold_coverage": n_gold / len(samples) if samples else 0.0,
            "pred_symlg_coverage": int(conv["converted"]) / len(samples) if samples else 0.0,
        }
        results.append(row)
        for sid in samples:
            per_sample_rows.append(
                {
                    "model": model_tag,
                    "dataset": key,
                    "split": dataset_name,
                    "sample_id": sid,
                    "evaluated": int(sid in correct_map),
                    "official_correct": int(bool(correct_map.get(sid, False))),
                    "tags": "|".join(samples[sid].tags),
                }
            )
        logging.info(
            "%s %s SymLG ExpRate=%d/%d (%.2f%%), structure=%d/%d",
            tag,
            key,
            evaluated["official_correct"],
            total,
            100.0 * evaluated["official_correct"] / total if total else 0.0,
            evaluated["structure_correct"],
            s_total,
        )
    return results, per_sample_rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epoch", type=int, default=3)
    args = parser.parse_args()

    WORK.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
        ],
    )
    env = base.build_env(WORK / "bin")
    epoch = args.epoch
    model_tag = f"e4_25_epoch{epoch}"

    all_results: list[dict] = []
    all_samples: list[dict] = []
    failures: list[dict] = []
    gold_meta: dict[str, dict] = {}

    # ---- E1: per-split conversion/evaluation, then aggregate ----
    e1_entries = e1_samples()
    e1_by_split: dict[str, dict[str, base.Sample]] = {s: {} for s in E1_SPLITS}
    for sid, (split, sample) in e1_entries.items():
        e1_by_split[split][sid] = sample
    e1_rows: list[dict] = []
    for split in E1_SPLITS:
        samples = e1_by_split[split]
        gold_tex = WORK / "tex/gold" / f"e1-{split}"
        gold_lg = WORK / "lg/gold" / f"e1-{split}"
        base.write_tex_inputs(gold_tex, {sid: s.gold_latex for sid, s in samples.items()})
        meta = base.convert_directory(
            tag=f"gold-e1-e4-{split}",
            tex_dir=gold_tex,
            lg_dir=gold_lg,
            work_root=WORK,
            env=env,
            jobs=8,
            timeout=900,
        )
        gold_meta[f"e1-{split}"] = meta
        run_dir = ROOT / f"results/runs/phase5-e4-25-epoch{epoch}-{split}"
        rows, sample_rows = run_dataset(
            key=f"e1-{split}",
            dataset_name=split,
            model_tag=model_tag,
            model_label=f"E4-25 epoch{epoch}（{split}）",
            samples=samples,
            run_ids=[(model_tag, run_dir)],
            gold_lg=gold_lg,
            n_gold=int(meta["converted"]),
            env=env,
            failures=failures,
        )
        e1_rows.extend(rows)
        all_samples.extend(sample_rows)
    # Aggregate E1 over splits, matching structural_exp_rate.py denominator.
    total = sum(r["official_total"] for r in e1_rows)
    correct = sum(r["official_correct"] for r in e1_rows)
    s_total = sum(r["structure_total"] for r in e1_rows)
    s_correct = sum(r["structure_correct"] for r in e1_rows)
    aggregate = {
        "model": model_tag,
        "model_label": f"E4-25 epoch{epoch}（E1 三测试集合并）",
        "dataset": "e1",
        "split": "test2014+2016+2019",
        "n_manifest": sum(r["n_manifest"] for r in e1_rows),
        "n_gold_symlg": sum(r["n_gold_symlg"] for r in e1_rows),
        "n_valid_predictions": sum(r["n_valid_predictions"] for r in e1_rows),
        "n_invalid_predictions": sum(r["n_invalid_predictions"] for r in e1_rows),
        "n_pred_symlg": sum(r["n_pred_symlg"] for r in e1_rows),
        "n_pred_conversion_failed": sum(r["n_pred_conversion_failed"] for r in e1_rows),
        "official_exp_rate": correct / total if total else 0.0,
        "official_correct": correct,
        "official_total": total,
        "structure_rate": s_correct / s_total if s_total else 0.0,
        "structure_correct": s_correct,
        "structure_total": s_total,
        "gold_coverage": sum(r["n_gold_symlg"] for r in e1_rows)
        / sum(r["n_manifest"] for r in e1_rows),
        "pred_symlg_coverage": sum(r["n_pred_symlg"] for r in e1_rows)
        / sum(r["n_manifest"] for r in e1_rows),
    }
    all_results.extend(e1_rows)
    all_results.append(aggregate)

    # ---- E2 and E2-B ----
    for key, manifest_path, run_id_suffix, dataset_name in (
        ("e2", E2_MANIFEST, "photo_test", "E2 490"),
        (
            "e2b",
            E2B_MANIFEST,
            "photo_test_210",
            "E2-B 210",
        ),
    ):
        samples = photo_samples(manifest_path)
        gold_tex = WORK / "tex/gold" / key
        gold_lg = WORK / "lg/gold" / key
        base.write_tex_inputs(gold_tex, {sid: s.gold_latex for sid, s in samples.items()})
        meta = base.convert_directory(
            tag=f"gold-{key}",
            tex_dir=gold_tex,
            lg_dir=gold_lg,
            work_root=WORK,
            env=env,
            jobs=8,
            timeout=900,
        )
        gold_meta[key] = meta
        run_dir = ROOT / f"results/runs/phase5-e4-25-epoch{epoch}-{run_id_suffix}"
        rows, sample_rows = run_dataset(
            key=key,
            dataset_name=dataset_name,
            model_tag=model_tag,
            model_label=f"E4-25 epoch{epoch}（{dataset_name}）",
            samples=samples,
            run_ids=[(model_tag, run_dir)],
            gold_lg=gold_lg,
            n_gold=int(meta["converted"]),
            env=env,
            failures=failures,
        )
        all_results.extend(rows)
        all_samples.extend(sample_rows)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "purpose": "supplementary_e4_25_symlg_structural_exp_rate",
        "model_inference": "none; frozen E4 unified-runner predictions reused",
        "epoch": epoch,
        "protocol": {
            "gold": "frozen manifest latex_raw/latex_target, re-emitted one space between lexical tokens",
            "prediction": "frozen raw_output where status == ok, re-emitted one space between lexical tokens; invalid outputs incorrect",
            "same_toolchain_as_E1": True,
            "failure_policy": "invalid status or conversion failure counts as incorrect; gold conversion failure excluded from denominator and reported",
            "gold_source_caveat": "gold-LaTeX SymLG protocol; not InkML-derived graph and not used for tuning",
        },
        "gold_conversion": gold_meta,
        "results": all_results,
        "failures": failures,
    }
    SUMMARY.mkdir(parents=True, exist_ok=True)
    (SUMMARY / "e4_25_symlg.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (SUMMARY / "e4_25_symlg_samples.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        fields = [
            "model",
            "dataset",
            "split",
            "sample_id",
            "evaluated",
            "official_correct",
            "tags",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_samples)

    lines = [
        f"# E4-25 epoch{epoch}：补充官方 SymLG 结构评测（gold-LaTeX 口径）",
        "",
        f"生成时间：{payload['generated_at']}",
        "",
        "复用冻结的 E4 统一 runner 预测；不重新推理、不调参。官方转换器与 LgEval 同 E1。",
        "",
        "| 数据集 | 有效预测 | SymLG ExpRate | 仅结构率 | gold 覆盖 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for row in all_results:
        if row.get("dataset") not in ("e1", "e2", "e2b"):
            continue
        lines.append(
            f"| {row['split']} | {row['n_valid_predictions']}/{row['n_manifest']} | "
            f"{100 * row['official_exp_rate']:.2f}% ({row['official_correct']}/{row['official_total']}) | "
            f"{100 * row['structure_rate']:.2f}% | {row['n_gold_symlg']}/{row['n_manifest']} |"
        )
    lines += [
        "",
        "口径：gold 来自冻结 manifest 的 caption LaTeX，经官方 `tex2symlg` 转为 SymLG，"
        "再由 LgEval 比较；无效状态或转换失败计错；gold 转换失败从分母排除并单独报告。",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(all_results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
