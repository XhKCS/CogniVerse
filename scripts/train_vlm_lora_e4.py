#!/usr/bin/env python3
"""Train the E4 25% Qwen3-VL LoRA adapter (smoke or formal mode).

The recipe mirrors the teammate adapter: LoRA r=16/alpha=32/dropout=.05 on the
language-model q/k/v/o/gate/up/down projections, frozen vision tower, 3 epochs,
effective batch 32, LR 1e-4, cosine, warmup 3%, max_len 512, BF16, gradient
checkpointing, seed 42.  The data are the repository's 1,988-row ``train25``
subset and 884-row ``val`` split, exported with the shared P6 prompt.

Formal training is deliberately gated behind ``--formal`` plus
``E4_FORMAL_CONFIRM=YES``; the default mode is a 32-row / 10-step smoke.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cogniverse.data.manifest import load_image, read_manifest  # noqa: E402

BASE = (
    ROOT
    / ".cache"
    / "models"
    / "Qwen3-VL-4B-Instruct"
    / "ebb281ec70b05090aa6165b016eac8ec08e71b17"
)
MANIFESTS = ROOT / "data" / "manifests"
LORA_TARGET = r".*language_model\..*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$"


def load_prompt(path: Path) -> str:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    prompt = data.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(f"No prompt in {path}")
    return prompt.strip()


def patch_vision_patch_embed(model) -> None:
    """Replace the non-overlapping Conv3d patch embed with an equivalent linear."""
    import types

    import torch.nn.functional as Fn

    pe = model.model.visual.patch_embed

    def fwd(self, hidden_states):
        weight = self.proj.weight.view(self.embed_dim, -1)
        return Fn.linear(hidden_states.to(weight.dtype), weight, self.proj.bias)

    pe.forward = types.MethodType(fwd, pe)


class VisionSFTCollator:
    """Mask everything except the assistant answer; keep the image placeholder aligned."""

    def __init__(self, processor, max_length: int):
        self.processor = processor
        self.max_length = max_length

    def __call__(self, examples):
        full_msgs, prompt_msgs, images = [], [], []
        for ex in examples:
            imgs = ex["images"]
            images.extend(imgs)
            full = [
                {
                    "role": message["role"],
                    "content": [
                        {"type": "image", "image": imgs[0]}
                        if content.get("type") == "image"
                        else content
                        for content in message["content"]
                    ],
                }
                for message in ex["messages"]
            ]
            full_msgs.append(full)
            prompt_msgs.append([full[0]])

        texts = self.processor.apply_chat_template(
            full_msgs, add_generation_prompt=False, tokenize=False
        )
        prompt_texts = self.processor.apply_chat_template(
            prompt_msgs, add_generation_prompt=True, tokenize=False
        )
        out = self.processor(images=images, text=texts, padding=True, return_tensors="pt")
        prompt_out = self.processor(
            images=images, text=prompt_texts, padding=False, return_tensors=None
        )
        prompt_lengths = [len(ids) for ids in prompt_out["input_ids"]]

        labels = out["input_ids"].clone()
        labels[out["attention_mask"] == 0] = -100
        for index in range(len(examples)):
            labels[index, : prompt_lengths[index]] = -100
        length = out["input_ids"].shape[1]
        if length > self.max_length:
            for key in ("input_ids", "attention_mask", "mm_token_type_ids"):
                if key in out:
                    out[key] = out[key][:, : self.max_length]
            labels = labels[:, : self.max_length]
        out["labels"] = labels
        return out


def read_rows(path: Path, split: str) -> list:
    return read_manifest(path, split)


def to_hf(rows, prompt: str) -> list[dict]:
    return [
        {
            "images": [load_image(ROOT / "data", row)],
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "image"}, {"type": "text", "text": prompt}],
                },
                {
                    "role": "assistant",
                    "content": [{"type": "text", "text": row.latex_target}],
                },
            ],
        }
        for row in rows
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "formal"), default="smoke")
    parser.add_argument("--train-manifest", type=Path, default=MANIFESTS / "train25.jsonl")
    parser.add_argument("--val-manifest", type=Path, default=MANIFESTS / "val.jsonl")
    parser.add_argument("--prompt-config", type=Path, default=ROOT / "configs" / "vlm_lora.yaml")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=32, help="smoke rows")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--max-steps", type=int, default=10, help="smoke steps")
    parser.add_argument("--bs", type=int, default=8)
    parser.add_argument("--accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--warmup", type=float, default=0.03)
    parser.add_argument("--max-len", type=int, default=512)
    parser.add_argument("--min-pixels", type=int, default=64 * 32 * 32)
    parser.add_argument("--max-pixels", type=int, default=256 * 32 * 32)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.mode == "formal" and os.environ.get("E4_FORMAL_CONFIRM") != "YES":
        raise SystemExit(
            "Formal E4 training is gated. Set E4_FORMAL_CONFIRM=YES only after "
            "explicit user approval."
        )

    import torch
    from datasets import Dataset
    from peft import LoraConfig, TaskType
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    from trl import SFTConfig, SFTTrainer

    if not BASE.is_dir():
        raise SystemExit(f"Base snapshot missing: {BASE}")
    prompt = load_prompt(args.prompt_config)
    train_rows = read_rows(args.train_manifest, "train25")
    if args.mode == "smoke":
        rng = random.Random(args.seed)
        train_rows = rng.sample(train_rows, min(args.limit, len(train_rows)))
    val_rows = read_rows(args.val_manifest, "val") if args.mode == "formal" else []
    train_ds = Dataset.from_list(to_hf(train_rows, prompt))
    val_ds = Dataset.from_list(to_hf(val_rows, prompt)) if val_rows else None

    output = (args.output or (
        ROOT
        / "checkpoints"
        / "qwen3vl_lora"
        / ("e4-25-smoke" if args.mode == "smoke" else "e4-25")
    )).resolve()
    if args.mode == "smoke" and output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.cuda.reset_peak_memory_stats()
    processor = AutoProcessor.from_pretrained(
        BASE, min_pixels=args.min_pixels, max_pixels=args.max_pixels
    )
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        BASE,
        torch_dtype=torch.bfloat16,
        attn_implementation="sdpa",
        local_files_only=True,
    )
    patch_vision_patch_embed(model)
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model.config.use_cache = False

    lora = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.lora_r,
        lora_alpha=2 * args.lora_r,
        lora_dropout=0.05,
        target_modules=LORA_TARGET,
    )
    total = len(train_ds)
    steps = (
        args.max_steps
        if args.mode == "smoke"
        else max(1, total * args.epochs // (args.bs * args.accum))
    )
    cfg = SFTConfig(
        output_dir=str(output),
        per_device_train_batch_size=args.bs,
        gradient_accumulation_steps=args.accum,
        num_train_epochs=1 if args.mode == "smoke" else args.epochs,
        max_steps=args.max_steps if args.mode == "smoke" else -1,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_steps=2 if args.mode == "smoke" else max(1, int(args.warmup * steps)),
        bf16=True,
        gradient_checkpointing=True,
        logging_steps=1 if args.mode == "smoke" else 10,
        save_strategy="no" if args.mode == "smoke" else "epoch",
        eval_strategy="no",
        max_length=args.max_len,
        report_to=[],
        dataloader_num_workers=0,
        remove_unused_columns=False,
        seed=args.seed,
    )
    trainer = SFTTrainer(
        model=model,
        args=cfg,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        processing_class=processor,
        peft_config=lora,
        data_collator=VisionSFTCollator(processor, args.max_len),
    )
    trainable = [(name, param) for name, param in trainer.model.named_parameters() if param.requires_grad]
    trainable_count = sum(param.numel() for _, param in trainable)
    bad = [
        name
        for name, _ in trainable
        if "lora" not in name or "language_model" not in name
    ]
    if bad:
        raise RuntimeError(f"Frozen-parameter assertion failed: {bad[:5]}")
    if int(os.environ.get("LOCAL_RANK", 0)) == 0:
        print(
            f"[e4] mode={args.mode} rows={total} steps={steps} "
            f"trainable={trainable_count/1e6:.2f}M tensors={len(trainable)}",
            flush=True,
        )

    trainer.train()
    trainer.save_model(str(output))
    processor.save_pretrained(str(output))

    peak_alloc = torch.cuda.max_memory_allocated() / 1024**2
    peak_reserved = torch.cuda.max_memory_reserved() / 1024**2
    meta = {
        "schema": "e4-lora-smoke-v1" if args.mode == "smoke" else "e4-lora-run-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "mode": args.mode,
        "base": str(BASE),
        "base_revision": BASE.name,
        "train_manifest": str(args.train_manifest.relative_to(ROOT)),
        "val_manifest": str(args.val_manifest.relative_to(ROOT)),
        "prompt_config": str(args.prompt_config.relative_to(ROOT)),
        "prompt_sha256": __import__("hashlib").sha256(prompt.encode()).hexdigest(),
        "rows": total,
        "val_rows": len(val_rows),
        "epochs": 1 if args.mode == "smoke" else args.epochs,
        "max_steps": args.max_steps if args.mode == "smoke" else None,
        "computed_steps": steps,
        "bs": args.bs,
        "accum": args.accum,
        "effective_batch": args.bs * args.accum,
        "lr": args.lr,
        "warmup": args.warmup,
        "max_len": args.max_len,
        "min_pixels": args.min_pixels,
        "max_pixels": args.max_pixels,
        "lora_r": args.lora_r,
        "lora_alpha": 2 * args.lora_r,
        "lora_dropout": 0.05,
        "seed": args.seed,
        "trainable_params": trainable_count,
        "trainable_tensors": len(trainable),
        "peak_allocated_mib": peak_alloc,
        "peak_reserved_mib": peak_reserved,
        "output": str(output.relative_to(ROOT)) if output.is_relative_to(ROOT) else str(output),
        "log_history": trainer.state.log_history,
    }

    if args.mode == "smoke":
        model.eval()
        sample = train_rows[0]
        message = [
            {
                "role": "user",
                "content": [
                    {"type": "image"},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        text = processor.apply_chat_template(
            [message], add_generation_prompt=True, tokenize=False
        )
        inputs = processor(
            text=text,
            images=[load_image(ROOT / "data", sample)],
            return_tensors="pt",
        ).to(model.device)
        with torch.no_grad():
            generated = model.generate(
                **inputs, max_new_tokens=64, do_sample=False
            )
        answer = processor.tokenizer.decode(
            generated[0, inputs["input_ids"].shape[1] :],
            skip_special_tokens=True,
        )
        meta["smoke_sample"] = {
            "sample_id": sample.sample_id,
            "gold": sample.latex_target,
            "raw_output": answer,
        }

    (output / "e4_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
