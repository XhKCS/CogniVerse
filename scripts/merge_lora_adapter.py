#!/usr/bin/env python3
"""Merge a saved PEFT LoRA adapter into the base Qwen3-VL model for export.

Example:
  CUDA_VISIBLE_DEVICES=0 envs/cv-vlm/.venv/bin/python scripts/merge_lora_adapter.py \
    --model .cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17 \
    --adapter checkpoints/qwen3vl_lora/repro-full \
    --output checkpoints/qwen3vl_lora/repro-full-merged
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="local Qwen3-VL base snapshot")
    parser.add_argument("--adapter", type=Path, required=True, help="PEFT LoRA adapter directory")
    parser.add_argument("--output", type=Path, required=True, help="merged HF model directory")
    parser.add_argument("--device", default="cpu", help="cpu or cuda:0")
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

    model_path = args.model.expanduser().resolve(strict=True)
    adapter_path = args.adapter.expanduser().resolve(strict=True)
    output = args.output.expanduser().resolve()
    if not (adapter_path / "adapter_config.json").is_file():
        raise SystemExit(f"Not a PEFT adapter directory: {adapter_path}")
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Output directory is not empty: {output}")

    processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        model_path,
        torch_dtype=torch.bfloat16,
        attn_implementation="sdpa",
        local_files_only=True,
        device_map={"": args.device},
    )
    peft_model = PeftModel.from_pretrained(
        model, adapter_path, is_trainable=False, local_files_only=True
    )
    merged = peft_model.merge_and_unload()
    output.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(output, safe_serialization=True, max_shard_size="5GB")
    processor.save_pretrained(output)
    print(f"[done] merged model saved to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
