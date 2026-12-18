#!/usr/bin/env python3
"""CPU-only verification of the E4-25 delivery and its integrated copy.

Checks the delivery checksums, frozen input hashes, adapter tensor/parameter
counts, sample-id coverage, selection rule, and recomputes layer-A validation
metrics from the delivered val884 predictions with the repository normalizer.
No model inference and no modification of delivery artifacts.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cogniverse.common.latex import analyze_latex, canonicalize_tokens  # noqa: E402

EXPECTED = {
    "train_file_sha256": "248c817aa6f420ba7bc5114557b73189201e97166913d8ce9af7533a9fed6eaf",
    "val_file_sha256": "988c5bbd568104101054fe6b07a7cf6121b0e881bbf80f1a50ad36ac2aeada74",
    "prompt_sha256": "458a172c966d763f0a73dc763e05789d85374788b22a283b49f91fe6c31d5754",
    "manifest_train25_sha256": "eece345d17ad0d2f649b9895d37ab2f2f5822f1e3b57f6d3010d4685e326a67e",
    "manifest_val_sha256": "65812ed394771af36e07cea07faf4d76da92beeddcdd17ccad8c25f7a1bda79c",
    "epoch1_sha256": "2295bedce3ef74ef7d4ab65645b993ac09083c08d13f94344f42071428fe4ae6",
    "epoch2_sha256": "a601838e444e77469250b3d1ea7d588976998fe26661f22a344c7a4b64dff95b",
    "epoch3_sha256": "a06c5c2bb1eca2ea8914af3cc14492faa971afb40b64edbe95f8c687f710d8d8",
    "selected_sha256": "a06c5c2bb1eca2ea8914af3cc14492faa971afb40b64edbe95f8c687f710d8d8",
}


def sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def levenshtein(first: tuple[str, ...], second: tuple[str, ...]) -> int:
    if len(second) > len(first):
        first, second = second, first
    previous = list(range(len(second) + 1))
    for index, left in enumerate(first, 1):
        current = [index]
        for k, right in enumerate(second, 1):
            current.append(
                min(
                    previous[k] + 1,
                    current[-1] + 1,
                    previous[k - 1] + (left != right),
                )
            )
        previous = current
    return previous[-1]


def adapter_stats(adapter_dir: Path) -> dict:
    from safetensors import safe_open

    weights = adapter_dir / "adapter_model.safetensors"
    config = adapter_dir / "adapter_config.json"
    with safe_open(str(weights), framework="pt") as handle:
        keys = list(handle.keys())
        parameters = sum(handle.get_tensor(key).numel() for key in keys)
    cfg = json.loads(config.read_text(encoding="utf-8"))
    return {
        "path": str(adapter_dir),
        "weights_sha256": sha256_file(weights),
        "config_sha256": sha256_file(config),
        "tensors": len(keys),
        "parameters": parameters,
        "r": cfg.get("r"),
        "lora_alpha": cfg.get("lora_alpha"),
        "lora_dropout": cfg.get("lora_dropout"),
        "base_model_name_or_path": cfg.get("base_model_name_or_path"),
        "peft_version": cfg.get("peft_version"),
    }


def score_val(rows: list[dict], gold: dict[str, str]) -> dict:
    correct = edits = gold_tokens = 0
    neds = []
    invalid = 0
    for row in rows:
        raw = row["raw_pred"]
        analyzed = analyze_latex(raw)
        if analyzed.error:
            invalid += 1
        gold_tokens_tuple = canonicalize_tokens(analyze_latex(gold[row["id"]]).tokens)
        pred_tokens = canonicalize_tokens(analyzed.tokens)
        ok = analyzed.error is None and pred_tokens == gold_tokens_tuple
        correct += int(ok)
        distance = levenshtein(pred_tokens, gold_tokens_tuple)
        edits += distance
        gold_tokens += len(gold_tokens_tuple)
        neds.append(distance / max(1, len(pred_tokens), len(gold_tokens_tuple)))
    n = len(rows)
    return {
        "samples": n,
        "norm_em": correct / n,
        "ser": edits / max(1, gold_tokens),
        "ned": sum(neds) / n,
        "analyzer_invalid": invalid,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--delivery", type=Path, default=ROOT / "reports/e4/E4_25_delivery"
    )
    parser.add_argument(
        "--adapters", type=Path, default=ROOT / "checkpoints/qwen3vl_lora/e4-25"
    )
    parser.add_argument(
        "--input-bundle", type=Path, default=ROOT / "reports/e4/E4_25_input_bundle"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "reports/e4/E4_25_delivery/integration_checks.json",
    )
    args = parser.parse_args()

    checks: dict[str, bool] = {}
    problems: list[str] = []
    manifest = json.loads(
        (args.delivery / "metadata/e4_run_manifest.json").read_text(encoding="utf-8")
    )

    # 1. Delivery checksums excluding adapters (stored under checkpoints/).
    checksum_lines = (
        (args.delivery / "metadata/checksums.sha256")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    checked = 0
    for line in checksum_lines:
        if not line.strip():
            continue
        expected, rel = line.split(maxsplit=1)
        rel = rel.strip()
        if rel.startswith("adapter/"):
            epoch = rel.split("/")[1]
            path = args.adapters / epoch / Path(rel).name
        else:
            path = args.delivery / rel
        if not path.is_file() or sha256_file(path) != expected:
            problems.append(f"checksum mismatch: {rel}")
        else:
            checked += 1
    checks["delivery_checksums"] = not problems
    checks["delivery_checksum_files_verified"] = checked == len(checksum_lines)

    # 2. Frozen input hashes and manifest identity.
    input_hashes = {
        "train_file_sha256": sha256_file(args.input_bundle / "e4_25_train.jsonl"),
        "val_file_sha256": sha256_file(args.input_bundle / "e4_25_val.jsonl"),
        "prompt_sha256": sha256_file(args.input_bundle / "prompt_p6.txt"),
        "manifest_train25_sha256": sha256_file(
            args.input_bundle / "manifests/train25.jsonl"
        ),
        "manifest_val_sha256": sha256_file(args.input_bundle / "manifests/val.jsonl"),
    }
    manifest_hashes = {
        "train_file_sha256": manifest["data"]["train_sha256"],
        "val_file_sha256": manifest["data"]["val_sha256"],
        "prompt_sha256": manifest["prompt"]["sha256_file"],
        "manifest_train25_sha256": manifest["data"]["manifest_train25_sha256"],
        "manifest_val_sha256": manifest["data"]["manifest_val_sha256"],
    }
    for key, expected in EXPECTED.items():
        if key in input_hashes:
            if input_hashes[key] != expected:
                problems.append(f"input hash mismatch: {key}")
            if manifest_hashes[key] != expected:
                problems.append(f"manifest input hash mismatch: {key}")
    checks["frozen_input_hashes_match"] = all(
        value == EXPECTED[key] for key, value in input_hashes.items()
    )

    # 3. Adapters: tensors/params/hashes.
    adapters = {
        name: adapter_stats(args.adapters / name)
        for name in ("epoch1", "epoch2", "epoch3", "selected")
    }
    for name, expected_key in (
        ("epoch1", "epoch1_sha256"),
        ("epoch2", "epoch2_sha256"),
        ("epoch3", "epoch3_sha256"),
        ("selected", "selected_sha256"),
    ):
        if adapters[name]["weights_sha256"] != EXPECTED[expected_key]:
            problems.append(f"adapter hash mismatch: {name}")
        if adapters[name]["tensors"] != 504 or adapters[name]["parameters"] != 33030144:
            problems.append(f"adapter tensor/parameter mismatch: {name}")
        if adapters[name]["r"] != 16 or adapters[name]["lora_alpha"] != 32:
            problems.append(f"adapter LoRA config mismatch: {name}")
    checks["adapters_match_manifest"] = all(
        adapters[name]["weights_sha256"] == manifest["artifacts"][f"{name}_adapter_sha256"]
        for name in ("epoch1", "epoch2", "epoch3")
    ) and adapters["selected"]["weights_sha256"] == manifest["artifacts"]["selected_adapter_sha256"]
    checks["selected_equals_epoch3"] = (
        adapters["selected"]["weights_sha256"] == adapters["epoch3"]["weights_sha256"]
    )

    # 4. Val sample coverage and recomputed metrics.
    gold_rows = read_jsonl(args.input_bundle / "e4_25_val.jsonl")
    manifest_val = read_jsonl(ROOT / "data/manifests/val.jsonl")
    gold = {row["id"]: row["gt"] for row in gold_rows}
    ids = [row["id"] for row in gold_rows]
    checks["val_matches_repo_manifest"] = (
        ids == [row["sample_id"] for row in manifest_val]
        and gold == {row["sample_id"]: row["latex_target"] for row in manifest_val}
    )
    recomputed = {}
    delivered = {}
    for epoch in (1, 2, 3):
        preds = read_jsonl(args.delivery / f"val_predictions/epoch{epoch}.jsonl")
        pred_ids = [row["id"] for row in preds]
        coverage_ok = (
            len(preds) == 884
            and len(set(pred_ids)) == 884
            and set(pred_ids) == set(gold)
            and [row["gt"] for row in preds]
            == [gold[row["id"]] for row in preds]
        )
        if not coverage_ok:
            problems.append(f"val coverage mismatch: epoch{epoch}")
        metric = score_val(preds, gold)
        recomputed[f"epoch{epoch}"] = metric
        delivered_metric = json.loads(
            (args.delivery / f"logs/val_metrics_epoch{epoch}.json").read_text(
                encoding="utf-8"
            )
        )
        delivered[f"epoch{epoch}"] = delivered_metric
        for key in ("norm_em", "ser", "ned"):
            if abs(metric[key] - delivered_metric[key]) > 1e-9:
                problems.append(
                    f"val metric mismatch epoch{epoch} {key}: "
                    f"{metric[key]} vs {delivered_metric[key]}"
                )
    checks["val_predictions_coverage"] = not any(
        p.startswith("val coverage") for p in problems
    )
    checks["val_metrics_reproduced"] = not any(
        p.startswith("val metric") for p in problems
    )

    # 5. Selection rule.
    eval_losses = {
        1: manifest["training"]["eval_loss_epoch1"],
        2: manifest["training"]["eval_loss_epoch2"],
        3: manifest["training"]["eval_loss_epoch3"],
    }
    ranking = sorted(
        (1, 2, 3),
        key=lambda e: (
            -delivered[f"epoch{e}"]["norm_em"],
            eval_losses[e],
            -e,
        ),
    )
    selected_epoch = ranking[0]
    checks["selection_rule_reproduced"] = (
        selected_epoch == 3 == manifest["validation"]["selected_epoch"]
    )
    if not checks["selection_rule_reproduced"]:
        problems.append("selection rule did not reproduce epoch3")

    # 6. Basic training manifest consistency.
    states = [
        json.loads(
            (args.delivery / f"logs/trainer_state_epoch{epoch}.json").read_text(
                encoding="utf-8"
            )
        )
        for epoch in (1, 2, 3)
    ]
    checks["trainer_steps_189"] = (
        [state["global_step"] for state in states] == [63, 126, 189]
        and manifest["training"]["total_optimizer_steps"] == 189
    )
    checks["no_nan_in_logged_losses"] = all(
        isinstance(item.get("loss"), (int, float))
        and item["loss"] == item["loss"]
        for state in states
        for item in state["log_history"]
        if "loss" in item
    )

    all_ok = all(checks.values()) and not problems
    payload = {
        "schema": "cogniverse-e4-25-integration-checks-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "status": "PASS" if all_ok else "FAIL",
        "checks": checks,
        "problems": problems,
        "delivery": str(args.delivery.relative_to(ROOT)),
        "adapters": adapters,
        "val_recomputed_layer_a": recomputed,
        "val_delivered_helper_metrics": delivered,
        "selected_epoch_by_rule": selected_epoch,
        "input_hashes": input_hashes,
        "manifest_notes": manifest.get("notes"),
        "peak_train_memory_recorded": {
            "peak_allocated_mib": manifest["training"]["peak_allocated_mib"],
            "peak_reserved_mib": manifest["training"]["peak_reserved_mib"],
        },
        "note": "CPU-only verification; delivery scripts were not executed. "
        "Official unified test/photo_test metrics are produced separately by "
        "the repository runner/scorer.",
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
