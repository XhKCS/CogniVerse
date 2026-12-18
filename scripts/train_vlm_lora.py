#!/usr/bin/env python3
"""Train a Qwen3-VL-4B-Instruct LoRA adapter on the repository manifests.

The default recipe matches the P6 LoRA setup used in this project: LoRA on the
language-model q/k/v/o/gate/up/down projections, frozen vision tower, BF16,
gradient checkpointing, SDPA, cosine schedule and effective batch 32.

Examples:
  # Full repository train split (writer/group-disjoint split)
  CUDA_VISIBLE_DEVICES=0 envs/cv-vlm/.venv/bin/python scripts/train_vlm_lora.py \
    --train-manifest data/manifests/train.jsonl \
    --val-manifest data/manifests/val.jsonl \
    --prompt-config configs/vlm_lora.yaml \
    --output checkpoints/qwen3vl_lora/repro-full

  # E4 25% data-efficiency arm
  CUDA_VISIBLE_DEVICES=0 envs/cv-vlm/.venv/bin/python scripts/train_vlm_lora.py \
    --train-manifest data/manifests/train25.jsonl \
    --val-manifest data/manifests/val.jsonl \
    --prompt-config configs/vlm_lora.yaml \
    --output checkpoints/qwen3vl_lora/repro-e4-25
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cogniverse.data.manifest import load_image, read_manifest  # noqa: E402

DEFAULT_MODEL = (
    ROOT
    / ".cache"
    / "models"
    / "Qwen3-VL-4B-Instruct"
    / "ebb281ec70b05090aa6165b016eac8ec08e71b17"
)
LORA_TARGET = r".*language_model\..*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$"


def load_prompt(path: Path) -> str:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    prompt = data.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(f"No prompt in {path}")
    return prompt.strip()


def patch_vision_patch_embed(model) -> None:
    """Use an equivalent linear patch-embed path for gradient checkpointing."""
    import types

    import torch.nn.functional as functional

    patch_embed = model.model.visual.patch_embed

    def forward(self, hidden_states):
        weight = self.proj.weight.view(self.embed_dim, -1)
        return functional.linear(hidden_states.to(weight.dtype), weight, self.proj.bias)

    patch_embed.forward = types.MethodType(forward, patch_embed)


class VisionSFTCollator:
    """Apply SFT loss only to the assistant answer while keeping image tokens aligned."""

    def __init__(self, processor, max_length: int):
        self.processor = processor
        self.max_length = max_length

    def __call__(self, examples):
        full_messages, prompt_messages, images = [], [], []
        for example in examples:
            batch_images = example["images"]
            images.extend(batch_images)
            full = [
                {
                    "role": message["role"],
                    "content": [
                        {"type": "image", "image": batch_images[0]}
                        if content.get("type") == "image"
                        else content
                        for content in message["content"]
                    ],
                }
                for message in example["messages"]
            ]
            full_messages.append(full)
            prompt_messages.append([full[0]])

        texts = self.processor.apply_chat_template(
            full_messages, add_generation_prompt=False, tokenize=False
        )
        prompt_texts = self.processor.apply_chat_template(
            prompt_messages, add_generation_prompt=True, tokenize=False
        )
        output = self.processor(
            images=images, text=texts, padding=True, return_tensors="pt"
        )
        prompt_output = self.processor(
            images=images, text=prompt_texts, padding=False, return_tensors=None
        )
        prompt_lengths = [len(ids) for ids in prompt_output["input_ids"]]
        labels = output["input_ids"].clone()
        labels[output["attention_mask"] == 0] = -100
        for index in range(len(examples)):
            labels[index, : prompt_lengths[index]] = -100
        length = output["input_ids"].shape[1]
        if length > self.max_length:
            for key in ("input_ids", "attention_mask", "mm_token_type_ids"):
                if key in output:
                    output[key] = output[key][:, : self.max_length]
            labels = labels[:, : self.max_length]
        output["labels"] = labels
        return output


def to_hf(rows, prompt: str, data_root: Path) -> list[dict]:
    return [
        {
            "images": [load_image(data_root, row)],
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "image"}, {"type": "text", "text": prompt}],
                },
                {"role": "assistant", "content": [{"type": "text", "text": row.latex_target}]},
            ],
        }
        for row in rows
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-manifest", type=Path, default=ROOT / "data/manifests/train.jsonl")
    parser.add_argument("--val-manifest", type=Path, default=ROOT / "data/manifests/val.jsonl")
    parser.add_argument("--data-root", type=Path, default=ROOT / "data")
    parser.add_argument("--prompt-config", type=Path, default=ROOT / "configs/vlm_lora.yaml")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=ROOT / "checkpoints/qwen3vl_lora/repro")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--bs", type=int, default=8)
    parser.add_argument("--accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--warmup", type=float, default=0.03)
    parser.add_argument("--max-len", type=int, default=512)
    parser.add_argument("--min-pixels", type=int, default=65536)
    parser.add_argument("--max-pixels", type=int, default=262144)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-val", action="store_true", help="skip loading the validation manifest")
    args = parser.parse_args()

    import torch
    from datasets import Dataset
    from peft import LoraConfig, TaskType
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    from trl import SFTConfig, SFTTrainer

    model_path = args.model.expanduser().resolve()
    if not model_path.is_dir():
        raise SystemExit(
            f"Base model snapshot not found: {model_path}\n"
            "Run the Qwen3-VL download command in README.md first."
        )
    for path in (args.train_manifest, args.val_manifest, args.prompt_config):
        if not path.is_file():
            raise SystemExit(f"Required input not found: {path}")

    prompt = load_prompt(args.prompt_config)
    train_rows = read_manifest(args.train_manifest)
    val_rows = [] if args.no_val else read_manifest(args.val_manifest)
    train_ds = Dataset.from_list(to_hf(train_rows, prompt, args.data_root))
    val_ds = Dataset.from_list(to_hf(val_rows, prompt, args.data_root)) if val_rows else None

    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.cuda.reset_peak_memory_stats()

    processor = AutoProcessor.from_pretrained(
        model_path,
        min_pixels=args.min_pixels,
        max_pixels=args.max_pixels,
        local_files_only=True,
    )
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        model_path,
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
        lora_dropout=args.lora_dropout,
        target_modules=LORA_TARGET,
    )
    total_rows = len(train_ds)
    steps = max(1, total_rows * args.epochs // (args.bs * args.accum))
    config = SFTConfig(
        output_dir=str(output),
        per_device_train_batch_size=args.bs,
        gradient_accumulation_steps=args.accum,
        num_train_epochs=args.epochs,
        max_steps=-1,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_steps=max(1, int(args.warmup * steps)),
        bf16=True,
        gradient_checkpointing=True,
        logging_steps=10,
        save_strategy="epoch",
        eval_strategy="no",
        max_length=args.max_len,
        report_to=[],
        dataloader_num_workers=0,
        remove_unused_columns=False,
        seed=args.seed,
    )
    trainer = SFTTrainer(
        model=model,
        args=config,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        processing_class=processor,
        peft_config=lora,
        data_collator=VisionSFTCollator(processor, args.max_len),
    )
    trainable = [(name, parameter) for name, parameter in trainer.model.named_parameters() if parameter.requires_grad]
    trainable_count = sum(parameter.numel() for _, parameter in trainable)
    bad = [name for name, _ in trainable if "lora" not in name or "language_model" not in name]
    if bad:
        raise RuntimeError(f"Frozen-parameter assertion failed: {bad[:5]}")
    print(
        f"[train] rows={total_rows} steps={steps} trainable={trainable_count/1e6:.2f}M "
        f"tensors={len(trainable)} output={output}",
        flush=True,
    )
    trainer.train()
    trainer.save_model(str(output))
    processor.save_pretrained(str(output))
    meta = {
        "schema": "cogniverse-lora-train-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "base": str(model_path),
        "base_revision": model_path.name,
        "train_manifest": str(args.train_manifest),
        "val_manifest": None if args.no_val else str(args.val_manifest),
        "rows": total_rows,
        "val_rows": len(val_rows),
        "epochs": args.epochs,
        "effective_batch": args.bs * args.accum,
        "computed_steps": steps,
        "lr": args.lr,
        "warmup": args.warmup,
        "max_len": args.max_len,
        "min_pixels": args.min_pixels,
        "max_pixels": args.max_pixels,
        "lora_r": args.lora_r,
        "lora_alpha": 2 * args.lora_r,
        "lora_dropout": args.lora_dropout,
        "seed": args.seed,
        "trainable_params": trainable_count,
        "trainable_tensors": len(trainable),
        "output": str(output),
        "log_history": trainer.state.log_history,
    }
    (output / "train_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[done] adapter saved to {output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
