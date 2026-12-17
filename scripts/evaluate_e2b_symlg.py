#!/usr/bin/env python3
"""Supplementary gold-LaTeX SymLG evaluation for frozen E2-B predictions.

This does not run inference and does not modify the frozen E1 main protocol.
It reuses the official toolchain and helper functions from
``scripts/evaluate_structural_exp_rate.py`` with the same conversion,
token-preserving normalization, failure policy and LgEval metrics.
"""

from __future__ import annotations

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

MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
MANIFEST = ROOT / "data/photo_test/testonly_210/data_root/manifests/photo_test.jsonl"
RUN_TEMPLATE = "results/runs/phase5-e2b-{model}-photo_test_210"
WORK = ROOT / ".cache/phase5/structural-exp-e2b"
SUMMARY = ROOT / "results/summary"
REPORT = ROOT / "reports/phase5/e2b_symlg.md"
LOG_PATH = ROOT / "reports/phase5/e2b_symlg.log"


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
        ],
    )
    log = logging.getLogger("e2b-symlg")
    env = base.build_env(WORK / "bin")

    rows = base.read_jsonl(MANIFEST)
    samples: dict[str, base.Sample] = {}
    for row in rows:
        sid = row["sample_id"]
        raw_gold = (row.get("latex_raw") or row.get("latex_target") or "").strip()
        gold = base.symbol_token_string(raw_gold)
        if gold is None:
            raise ValueError(f"{sid}: gold LaTeX failed tokenization")
        samples[sid] = base.Sample(
            sample_id=sid,
            split="photo_test_210",
            gold_latex=gold,
            tags=list(row.get("tags") or []),
        )
    gold_tex = WORK / "tex/gold"
    gold_lg = WORK / "lg/gold"
    base.write_tex_inputs(gold_tex, {sid: s.gold_latex for sid, s in samples.items()})
    gold_meta = base.convert_directory(
        tag="gold-e2b",
        tex_dir=gold_tex,
        lg_dir=gold_lg,
        work_root=WORK,
        env=env,
        jobs=8,
        timeout=900,
    )
    n_gold = int(gold_meta["converted"])

    results = []
    per_sample_rows = []
    failures = []
    for model in MODELS:
        pred_path = ROOT / RUN_TEMPLATE.format(model=model) / "predictions.jsonl"
        preds = {row["sample_id"]: row for row in base.read_jsonl(pred_path)}
        missing = sorted(set(samples) - set(preds))
        if missing:
            raise RuntimeError(f"{model}: {len(missing)} missing predictions")
        valid_texts: dict[str, str] = {}
        invalid_ids: list[str] = []
        for sid in samples:
            pred = preds[sid]
            text = base.symbol_token_string(pred.get("raw_output") or "")
            if pred.get("status") == "ok" and text:
                valid_texts[sid] = text
            else:
                invalid_ids.append(sid)
        tag = f"{model}-e2b"
        tex_dir = WORK / "tex/pred" / tag
        out_dir = WORK / "lg/pred" / tag
        base.write_tex_inputs(tex_dir, valid_texts)
        conv = base.convert_directory(
            tag=tag,
            tex_dir=tex_dir,
            lg_dir=out_dir,
            work_root=WORK,
            env=env,
            jobs=8,
            timeout=900,
        )
        for sid in conv["missing"]:
            failures.append({"model": model, "sample_id": sid, "reason": "tex2symlg_no_output"})
        for sid in invalid_ids:
            failures.append({"model": model, "sample_id": sid, "reason": "invalid_prediction_status"})
        evaluated = base.run_evaluate(
            model=model,
            split="photo_test_210",
            pred_dir=out_dir,
            gold_dir=gold_lg,
            work_root=WORK,
            env=env,
        )
        correct_map = evaluated["per_sample"]
        total = int(evaluated["official_total"])
        s_total = int(evaluated["structure_total"])
        results.append(
            {
                "model": model,
                "model_label": base.MODEL_LABELS[model],
                "split": "photo_test_210",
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
                "gold_coverage": n_gold / len(samples),
                "pred_symlg_coverage": int(conv["converted"]) / len(samples),
            }
        )
        for sid in samples:
            per_sample_rows.append(
                {
                    "model": model,
                    "sample_id": sid,
                    "evaluated": int(sid in correct_map),
                    "official_correct": int(bool(correct_map.get(sid, False))),
                    "tags": "|".join(samples[sid].tags),
                }
            )
        log.info(
            "%s E2-B SymLG ExpRate=%d/%d (%.2f%%), structure=%d/%d",
            model,
            evaluated["official_correct"],
            total,
            100.0 * evaluated["official_correct"] / total,
            evaluated["structure_correct"],
            s_total,
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "purpose": "supplementary_e2b_symlg_structural_exp_rate",
        "model_inference": "none; frozen E2-B predictions reused",
        "protocol": {
            "gold": "E2-B manifest latex_target, re-emitted one space between lexical tokens",
            "prediction": "frozen E2-B raw_output where status == ok, re-emitted one space between lexical tokens; invalid outputs incorrect",
            "same_toolchain_as_E1": True,
            "failure_policy": "invalid status or conversion failure counts as incorrect; gold conversion failure excluded from denominator and reported",
            "gold_source_caveat": "gold-LaTeX SymLG protocol; not InkML-derived graph and not used for tuning",
        },
        "gold_conversion": gold_meta,
        "results": results,
        "failures": failures,
    }
    (SUMMARY / "e2b_symlg.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (SUMMARY / "e2b_symlg_samples.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["model", "sample_id", "evaluated", "official_correct", "tags"])
        writer.writeheader()
        writer.writerows(per_sample_rows)
    lines = [
        "# E2-B 210 条实拍：补充官方 SymLG 结构评测（gold-LaTeX 口径）",
        "",
        f"生成时间：{payload['generated_at']}",
        "",
        "复用冻结的 E2-B 预测；不重新推理、不调参。官方转换器与 LgEval 同 E1。",
        "",
        "| 模型 | 有效预测 | SymLG ExpRate | 仅结构率 | gold 覆盖 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for row in results:
        lines.append(
            f"| {row['model_label']} | {row['n_valid_predictions']}/210 | "
            f"{100*row['official_exp_rate']:.2f}% ({row['official_correct']}/{row['official_total']}) | "
            f"{100*row['structure_rate']:.2f}% | {row['n_gold_symlg']}/210 |"
        )
    lines += [
        "",
        "口径：gold 来自 E2-B manifest 的 caption LaTeX，经官方 `tex2symlg` 转为 SymLG，"
        "再由 LgEval 比较；无效状态或转换失败计错；gold 转换失败从分母排除并单独报告。",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
