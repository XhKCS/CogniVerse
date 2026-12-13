#!/usr/bin/env python3
"""Validate the E4 smoke artifacts without loading the model."""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "checkpoints" / "qwen3vl_lora" / "e4-25-smoke"
META = RUN / "e4_meta.json"


def main() -> int:
    if not META.is_file():
        raise SystemExit(f"missing smoke metadata: {META}")
    meta = json.loads(META.read_text(encoding="utf-8"))
    errors = []
    if meta.get("mode") != "smoke":
        errors.append("mode is not smoke")
    params = meta.get("trainable_params")
    if not isinstance(params, int) or not 32_000_000 <= params <= 34_000_000:
        errors.append(f"unexpected trainable params: {params}")
    if not meta.get("trainable_tensors"):
        errors.append("no trainable tensors")
    losses = [
        row["loss"]
        for row in meta.get("log_history", [])
        if isinstance(row.get("loss"), (int, float))
    ]
    if not losses:
        errors.append("no loss entries")
    elif any(not math.isfinite(float(value)) for value in losses):
        errors.append("non-finite loss")
    if not (RUN / "adapter_model.safetensors").is_file():
        errors.append("adapter_model.safetensors missing")
    if not (RUN / "adapter_config.json").is_file():
        errors.append("adapter_config.json missing")
    output = (meta.get("smoke_sample") or {}).get("raw_output")
    if not isinstance(output, str) or not output.strip():
        errors.append("smoke generation is empty")
    peak = meta.get("peak_reserved_mib")
    if isinstance(peak, (int, float)) and peak > 80 * 1024:
        errors.append(f"peak reserved memory too high: {peak} MiB")

    if errors:
        print("FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print(
        "PASS: "
        f"trainable={params/1e6:.2f}M, "
        f"steps={meta.get('computed_steps')}, "
        f"peak_reserved={peak:.0f} MiB, "
        f"raw_output={output[:80]!r}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
