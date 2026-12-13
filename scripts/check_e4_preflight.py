#!/usr/bin/env python3
"""CPU-only E4 preflight: validate P6 SFT data, package stack, and GPU 0 state."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "data" / "sft_e4" / "audit.json"
OUT = ROOT / "reports" / "phase5" / "e4_preflight.json"
BASE = (
    ROOT
    / ".cache"
    / "models"
    / "Qwen3-VL-4B-Instruct"
    / "ebb281ec70b05090aa6165b016eac8ec08e71b17"
)
EXPECTED = {"train": 7951, "train25": 1988, "val": 884}
MIN_FREE_MIB = 24000
MAX_UTIL_PCT = 20


def versions() -> dict:
    from importlib.metadata import version

    return {
        name: version(name)
        for name in ("torch", "transformers", "peft", "trl", "datasets")
    }


def gpu_state() -> dict:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=index,utilization.gpu,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "reason": f"nvidia-smi failed: {exc}"}
    rows = []
    for line in out.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 4:
            continue
        try:
            rows.append(
                {
                    "index": int(parts[0]),
                    "util_pct": int(parts[1]),
                    "used_mib": int(parts[2]),
                    "free_mib": int(parts[3]),
                }
            )
        except ValueError:
            continue
    gpu0 = next((row for row in rows if row["index"] == 0), None)
    if gpu0 is None:
        return {"available": False, "reason": "GPU 0 not found", "gpus": rows}
    available = (
        gpu0["free_mib"] >= MIN_FREE_MIB and gpu0["util_pct"] <= MAX_UTIL_PCT
    )
    return {
        "available": available,
        "reason": None
        if available
        else (
            f"GPU 0 busy: util={gpu0['util_pct']}% free={gpu0['free_mib']} MiB; "
            f"require util<={MAX_UTIL_PCT}% and free>={MIN_FREE_MIB} MiB"
        ),
        "gpu0": gpu0,
        "gpus": rows,
    }


def main() -> int:
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    errors = []
    checks = audit.get("checks", {})
    if checks.get("train25_ids_subset_train") is not True:
        errors.append("train25 is not a train subset")
    if checks.get("train25_rows_equal_train") is not True:
        errors.append("train25 rows differ from train")
    if checks.get("train25_val_group_disjoint") is not True:
        errors.append("train25/val group overlap")
    if checks.get("no_official_test_id_overlap") is not True:
        errors.append("official test ID overlap")
    if checks.get("image_sha256_all_match") is not True:
        errors.append("image SHA mismatch")
    if checks.get("p6_prompt_shared") is not True:
        errors.append("P6 prompt mismatch")
    if audit.get("counts") != EXPECTED:
        errors.append(f"unexpected counts: {audit.get('counts')}")
    if not BASE.is_dir():
        errors.append(f"base snapshot missing: {BASE}")

    first = json.loads(
        (ROOT / "data" / "sft_e4" / "crohme_train25.json").read_text(encoding="utf-8")
    )[0]
    user = first["conversations"][0]["value"]
    if not user.startswith("<image>You are an expert in handwritten mathematical formula recognition"):
        errors.append("E4 SFT does not start with the P6 role sentence")

    payload = {
        "status": "PASS" if not errors else "FAIL",
        "generated_at": datetime.now(UTC).isoformat(),
        "errors": errors,
        "data": {
            "audit": "data/sft_e4/audit.json",
            "audit_sha256": audit.get("sha256"),
            "counts": audit.get("counts"),
            "prompt_sha256": audit.get("prompt_sha256"),
            "sft_sha256": audit.get("sft_sha256"),
            "checks": checks,
        },
        "base": str(BASE.relative_to(ROOT)),
        "versions": versions(),
        "gpu0": gpu_state(),
        "smoke": {
            "allowed": False,
            "reason": "preflight only; run scripts/run_e4_smoke.sh after GPU 0 is free",
        },
    }
    payload["smoke"]["allowed"] = payload["status"] == "PASS" and payload["gpu0"]["available"]
    if payload["status"] == "PASS" and not payload["gpu0"]["available"]:
        payload["smoke"]["reason"] = payload["gpu0"].get("reason")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
