"""Qwen3-VL-4B LoRA SFT（TRL）。见 执行规划.md §4.1。

单卡冒烟: python train_lora.py --smoke
双卡全量: CUDA_VISIBLE_DEVICES=2,3 torchrun --nproc_per_node=2 train_lora.py ...
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from infer import load_prompt, load_image, patch_vision_patch_embed  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = os.path.join(ROOT, "models", "Qwen3-VL-4B-Instruct")
LORA_TARGET = r".*language_model\..*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$"


class VisionSFTCollator:
    """视觉 SFT 数据整理器：label 只保留 assistant 回答段。

    TRL 自带视觉数据整理器对 prompt/图像占位 token 也计算损失，这里改为：
    先只处理 prompt 部分，通过长度差定位 assistant 段起点，其余全部置 -100。
    """

    def __init__(self, processor, max_length=1024):
        self.processor = processor
        self.max_length = max_length
        self.im_end = "<" + "|im_end|" + ">"

    def __call__(self, examples):
        full_msgs, prompt_msgs, images = [], [], []
        for ex in examples:
            imgs = ex["images"]
            images.extend(imgs)
            fm = [{"role": m["role"],
                   "content": [{"type": "image", "image": imgs[0]} if c.get("type") == "image" else c
                               for c in m["content"]]} for m in ex["messages"]]
            full_msgs.append(fm)
            prompt_msgs.append([fm[0]])
        texts = self.processor.apply_chat_template(full_msgs, add_generation_prompt=False, tokenize=False)
        ptexts = self.processor.apply_chat_template(prompt_msgs, add_generation_prompt=True, tokenize=False)

        out = self.processor(images=images, text=texts, padding=True, return_tensors="pt")
        # prompt 段同样带图处理，图像占位 token 数才能与完整序列对齐
        pout = self.processor(images=images, text=ptexts, padding=False, return_tensors=None)
        plen = [len(ids) for ids in pout["input_ids"]]

        labels = out["input_ids"].clone()
        labels[out["attention_mask"] == 0] = -100
        for i in range(len(examples)):
            labels[i, : plen[i]] = -100
        # 截断只可能切掉 assistant 尾部（图像占位段在前 ~100 token 内），
        # 但必须同步裁剪所有逐 token 张量，否则 shape 不一致。
        L = out["input_ids"].shape[1]
        if L > self.max_length:
            for key in ("input_ids", "attention_mask", "mm_token_type_ids"):
                if key in out:
                    out[key] = out[key][:, : self.max_length]
            labels = labels[:, : self.max_length]
        out["labels"] = labels
        return out


def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def to_hf(rows, user):
    return [
        {
            "images": [load_image(r["image"])],
            "messages": [
                {"role": "user", "content": [
                    {"type": "image"},
                    {"type": "text", "text": user},
                ]},
                {"role": "assistant", "content": [
                    {"type": "text", "text": r["gt"]},
                ]},
            ],
        }
        for r in rows
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default=os.path.join(ROOT, "data/processed/train.jsonl"))
    ap.add_argument("--val", default=os.path.join(ROOT, "data/processed/val.jsonl"))
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out", default=os.path.join(ROOT, "outputs"))
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--bs", type=int, default=4)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=float, default=0.03)
    ap.add_argument("--max-len", type=int, default=1024)
    ap.add_argument("--min-pixels", type=int, default=64 * 32 * 32)
    ap.add_argument("--max-pixels", type=int, default=256 * 32 * 32)  # 与团队 vlm_shared.yaml 等效
    ap.add_argument("--lora-r", type=int, default=16)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()

    _, user = load_prompt(args.prompt_file)
    train_rows = read_jsonl(args.train)
    val_rows = read_jsonl(args.val)
    if args.smoke:
        train_rows, val_rows = train_rows[:50], val_rows[:8]

    import torch
    from datasets import Dataset
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    from peft import LoraConfig, TaskType
    from trl import SFTConfig, SFTTrainer

    train_ds = Dataset.from_list(to_hf(train_rows, user))
    val_ds = Dataset.from_list(to_hf(val_rows, user))

    proc = AutoProcessor.from_pretrained(args.model, min_pixels=args.min_pixels, max_pixels=args.max_pixels)
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        args.model, torch_dtype=torch.bfloat16, attn_implementation="sdpa"
    )
    patch_vision_patch_embed(model)
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()

    lora = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.lora_r,
        lora_alpha=2 * args.lora_r,
        lora_dropout=0.05,
        target_modules=LORA_TARGET,
    )

    n_train = len(train_ds)
    eff_batch = args.bs * args.accum * max(torch.cuda.device_count(), 1)
    total_steps = max(1, int(n_train * args.epochs / eff_batch))
    cfg = SFTConfig(
        output_dir=os.path.join(args.out, "smoke" if args.smoke else "lora_run"),
        per_device_train_batch_size=args.bs,
        gradient_accumulation_steps=args.accum,
        num_train_epochs=args.epochs if not args.smoke else 1,
        max_steps=20 if args.smoke else -1,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_steps=max(1, int(args.warmup * total_steps)) if not args.smoke else 2,
        bf16=True,
        gradient_checkpointing=True,
        logging_steps=10 if not args.smoke else 1,
        save_strategy="no" if args.smoke else "epoch",
        eval_strategy="no" if args.smoke else "epoch",
        max_length=args.max_len,
        report_to=[],
        dataloader_num_workers=4,
        seed=42,
    )
    trainer = SFTTrainer(
        model=model,
        args=cfg,
        train_dataset=train_ds,
        eval_dataset=None if args.smoke else val_ds,
        processing_class=proc,
        peft_config=lora,
        data_collator=VisionSFTCollator(proc, args.max_len),
    )

    trainable = [(n, p) for n, p in trainer.model.named_parameters() if p.requires_grad]
    tot = sum(p.numel() for _, p in trainable)
    bad = [n for n, _ in trainable if "lora" not in n or "language_model" not in n]
    print(f"[train] 可训参数 {tot/1e6:.1f}M，共 {len(trainable)} 个张量，非 LoRA/非语言模型参数: {len(bad)}", flush=True)
    if bad:
        raise RuntimeError(f"冻结断言失败，示例: {bad[:5]}")
    if int(os.environ.get("LOCAL_RANK", 0)) == 0:
        print(f"[train] 样本 {n_train}，有效 batch {eff_batch}，总 step ≈ {int(n_train * args.epochs / eff_batch)}", flush=True)

    trainer.train()
    if not args.smoke:
        trainer.save_model(os.path.join(args.out, "lora_final"))
    else:
        trainer.save_model(os.path.join(args.out, "smoke_adapter"))
    if int(os.environ.get("LOCAL_RANK", 0)) == 0:
        print("[train] 完成", flush=True)


if __name__ == "__main__":
    main()
