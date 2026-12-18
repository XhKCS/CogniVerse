"""通用批量推理（零样本 / LoRA 共用）。见 执行规划.md §2.1。

prompt 文件格式：纯文本；若含 "###SYSTEM" / "###USER" 标记则分两段。
"""
import argparse
import json
import os
import torch
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = os.path.join(ROOT, "models", "Qwen3-VL-4B-Instruct")


def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def load_prompt(path):
    txt = open(path, encoding="utf-8").read().strip()
    if "###SYSTEM" in txt:
        parts = txt.split("###USER")
        system = parts[0].replace("###SYSTEM", "").strip()
        user = parts[1].strip()
        return system, user
    return None, txt


def load_image(path):
    im = Image.open(path)
    if im.mode != "RGB":
        import numpy as np
        im = im.convert("L")
        # BTTR 原始 BMP 为黑底白字，反转为白底黑字以匹配模型预训练分布（团队 data_contract.md）
        if np.asarray(im).mean() < 128:
            im = ImageOps.invert(im)
        im = im.convert("RGB")
    return im


def patch_vision_patch_embed(model):
    """Qwen3-VL vision patch_embed 是不重叠 Conv3d(k=s=(2,16,16))，等价于展平权重后的
    Linear；cuDNN 在 A10 上单次 conv 前向要 ~2.2s（bf16，占整个前向 95%+），
    换成 F.linear 后 ~0.1ms，数值一致（bf16 舍入级差异）。"""
    import types
    import torch.nn.functional as Fn
    pe = model.model.visual.patch_embed

    def fwd(self, hidden_states):
        w = self.proj.weight.view(self.embed_dim, -1)
        return Fn.linear(hidden_states.to(w.dtype), w, self.proj.bias)

    pe.forward = types.MethodType(fwd, pe)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-new-tokens", type=int, default=256)
    ap.add_argument("--min-pixels", type=int, default=64 * 32 * 32)
    ap.add_argument("--max-pixels", type=int, default=256 * 32 * 32)  # 与团队 vlm_shared.yaml 等效
    ap.add_argument("--shard", default="0/1")
    args = ap.parse_args()

    si, sn = map(int, args.shard.split("/"))
    rows = read_jsonl(args.data)
    if args.limit:
        rows = rows[: args.limit]
    rows = rows[si::sn]

    done = set()
    if os.path.exists(args.out):
        done = {r["id"] for r in read_jsonl(args.out)}
    rows = [r for r in rows if r["id"] not in done]
    print(f"[infer] shard {si}/{sn}: {len(rows)} 条待推理（已跳过 {len(done)}）", flush=True)
    if not rows:
        return

    system, user = load_prompt(args.prompt_file)

    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    proc = AutoProcessor.from_pretrained(args.model, min_pixels=args.min_pixels, max_pixels=args.max_pixels)
    proc.tokenizer.padding_side = "left"
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        args.model, torch_dtype=torch.bfloat16, attn_implementation="sdpa"
    ).cuda()
    patch_vision_patch_embed(model)
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
        print(f"[infer] adapter 已加载: {args.adapter}", flush=True)
    model.eval()

    with open(args.out, "a", encoding="utf-8") as fout:
        for i in range(0, len(rows), args.batch):
            chunk = rows[i : i + args.batch]
            msgs = []
            imgs = []
            for r in chunk:
                m = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": user}]}]
                if system:
                    m.insert(0, {"role": "system", "content": [{"type": "text", "text": system}]})
                msgs.append(m)
                imgs.append(load_image(r["image"]))
            text = proc.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
            inputs = proc(text=text, images=imgs, return_tensors="pt", padding=True).to(model.device)
            with torch.no_grad():
                out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
            gen = out[:, inputs["input_ids"].shape[1]:]
            preds = proc.tokenizer.batch_decode(gen, skip_special_tokens=True)
            for r, p in zip(chunk, preds):
                fout.write(json.dumps({"id": r["id"], "image": r["image"], "gt": r["gt"], "raw_pred": p},
                                      ensure_ascii=False) + "\n")
            fout.flush()
            print(f"[infer] {min(i + args.batch, len(rows))}/{len(rows)}", flush=True)


if __name__ == "__main__":
    main()
