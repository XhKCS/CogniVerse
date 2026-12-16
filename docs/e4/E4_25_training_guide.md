# E4 25% 数据效率探索实验：外部 LoRA 训练交付指导文档

**版本**：v1.0（2026-12-16）  
**执行对象**：负责提供当前 Qwen3-VL LoRA 版本的同伴及其 Agent  
**交付目标**：按照本文件完成 **E4-25 单臂 LoRA 训练**，将 adapter、训练日志、元数据和验证预测交付给 CogniVerse 项目组。  
**实验编号**：`E4-25-Qwen3VL-LoRA`  
**配套输入包**：`E4_25_input_bundle.zip`（SHA256 `df47d1f4271c05fb6a6d17cf79941efceb9f74284f9f507954e66a90bc9d035c`）

> 本文件是可直接交给 Agent 执行的操作规范。请先完整阅读“边界与禁止事项”“训练协议”“验收清单”，再开始运行。若发现环境、数据或显存不符合本文件要求，**停止并回报**，不要自行修改协议。

---

## 0. 一页速览（Agent 必须先确认）

1. **只训练 25% 单臂**：使用我们提供的冻结数据 `e4_25_train.jsonl`（**1,988 条**），不要自行从你方 8,835/8,194 训练集抽样，也不要训练 100% 数据对照臂。已有 M3 adapter 保持不动，仅作为项目组的参考线。
2. **基座不变**：`Qwen/Qwen3-VL-4B-Instruct`，revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`，与你训练当前 M3 时使用的同一份模型快照。
3. **训练配方与 M3 对齐**：LoRA `r=16`、`alpha=32`、`dropout=0.05`，仅注入语言模型 `q/k/v/o/gate/up/down` 投影；3 epochs；全局有效 batch 32（推荐单卡 `bs=8 × accum=4`）；AdamW `lr=1e-4`、cosine、warmup 3%、`max_len=512`、BF16、gradient checkpointing、SDPA、seed 42。
4. **P6 prompt 原样使用**：必须使用输入包中的 `prompt_p6.txt`，不得改写、增删或换行重排。
5. **验证集只用我们提供的 `e4_25_val.jsonl`（884 条）**；不得使用 CROHME test2014/2016/2019、我们项目的 photo_test（E2/E2-B）或 E5 退化集进行训练、选模或调参。
6. **交付**：3 个 epoch 的 adapter（仅 adapter 权重，不含优化器状态）+ 最终 `selected` adapter + 训练日志/`trainer_state.json` + 验证预测与指标 + `e4_run_manifest.json` + SHA256 清单。项目组会在统一评分器下复核并完成 E1/E2/E2-B 正式评测。

---

## 1. 实验背景与口径说明

CogniVerse 项目已有三条主路线：

- **M1**：BTTR 专用模型；
- **M2**：Qwen3-VL-4B-Instruct 零样本；
- **M3**：Qwen3-VL-4B-Instruct + 你方提供的 LoRA adapter（在 8,194 条训练样本上微调，3 epochs）。

E4 是**探索性单臂数据效率实验**：只新训练一个使用 25% 冻结训练子集的 adapter（下称 **E4-25**），与现有 M3 作为参考线比较。由于现有 M3 的训练池是你方的 8,194 条随机划分，而 E4-25 使用我们项目的 `train25`（从本项目 7,951 条 writer/group 不相交 train 中分层抽取的 1,988 条），两者不是严格嵌套的 100%/25% 对照；因此项目组在报告中会明确标注为“固定 3 epoch 下的探索性数据规模比较”，不会把它写成严格受控的数据效率曲线。**本次任务只需要你完成 25% 这一臂的训练，不需要训练 100% 臂。**

---

## 2. 输入包与文件校验

### 2.1 输入包位置与内容

将 `E4_25_input_bundle.zip` 解压到你的工作目录 `$E4_WORK`，例如：

```bash
export E4_WORK=/path/to/e4_work
export E4_INPUT="$E4_WORK/E4_25_input_bundle"
mkdir -p "$E4_WORK"
unzip -q /path/to/E4_25_input_bundle.zip -d "$E4_WORK"
cd "$E4_INPUT"
sha256sum -c CHECKSUMS.sha256
```

解压后目录结构：

```text
E4_25_input_bundle/
├── e4_25_train.jsonl          # 1,988 条训练样本：{id, image, gt, gt_tokens}
├── e4_25_val.jsonl            # 884 条内部验证样本：同 schema
├── prompt_p6.txt              # 冻结 P6 prompt
├── processed/images/
│   ├── train/                 # 1,988 张 canonical PNG（白底黑字）
│   └── val/                   # 884 张 canonical PNG
├── manifests/
│   ├── train25.jsonl          # 本项目冻结 manifest（原始字段）
│   └── val.jsonl              # 本项目冻结 manifest（原始字段）
├── sft_e4/
│   ├── crohme_train25.json    # ShareGPT 格式导出（项目原始产物）
│   ├── crohme_val.json
│   ├── dataset_info.json
│   └── audit.json             # 数据审计记录
├── tools/
│   ├── layer_a_latex.py       # 项目层 A 规范化实现
│   └── score_e4_val.py        # 验证集评分辅助脚本（选模用）
├── README_INPUT.md
└── CHECKSUMS.sha256
```

**注意**：`e4_25_train.jsonl` / `e4_25_val.jsonl` 中的 `image` 是相对 `$E4_INPUT` 的路径。请保持当前工作目录为 `$E4_INPUT`，或将 JSONL 中的 `image` 改为你的绝对路径，但**不要修改任何图片、标签、样本集合或 prompt**。

### 2.2 必须核对的文件 SHA256

| 文件（相对 `$E4_INPUT`） | 预期 SHA256 |
| --- | --- |
| `E4_25_input_bundle.zip`（外层压缩包） | `df47d1f4271c05fb6a6d17cf79941efceb9f74284f9f507954e66a90bc9d035c` |
| `e4_25_train.jsonl` | `248c817aa6f420ba7bc5114557b73189201e97166913d8ce9af7533a9fed6eaf` |
| `e4_25_val.jsonl` | `988c5bbd568104101054fe6b07a7cf6121b0e881bbf80f1a50ad36ac2aeada74` |
| `prompt_p6.txt` | `458a172c966d763f0a73dc763e05789d85374788b22a283b49f91fe6c31d5754` |
| `sft_e4/crohme_train25.json` | `311463e2840a4bf72aaad4653592c20b44b74dc5b54b5dd62a25d9689aa43a81` |
| `sft_e4/crohme_val.json` | `4535ccc535fb54f57b0277cd1bc29c33db642a70a0d9db94165bef7b7e1633a7` |
| `sft_e4/audit.json` | `755e7313cb46d459959ba029c7b89ce235e2a4567064d44e4a798c208a6754a2` |
| `manifests/train25.jsonl` | `eece345d17ad0d2f649b9895d37ab2f2f5822f1e3b57f6d3010d4685e326a67e` |
| `manifests/val.jsonl` | `65812ed394771af36e07cea07faf4d76da92beeddcdd17ccad8c25f7a1bda79c` |
| `tools/score_e4_val.py` | `2fec9579cddad3b79a60890946d0140e21b4697e3d6a6791b854d6fa2f5f9980` |

`prompt_p6.txt` 文件带结尾换行时 SHA256 为 `458a172c...`；用 `.strip()` 后的 360 字符文本 SHA256 为 `1dcee5c1593d79c9a6e496c45cd69e6d14f61816d21d6f28bcbe665c97f5517f`。你现有的 `cv_bundle/prompts/chosen_prompt.txt` 在 `.strip()` 后与它完全一致。

### 2.3 数据规模与来源（用于日志审计）

- 训练集：1,988 条 = 本项目冻结 `train` 7,951 条的 25%（分层抽样），`train25` 是 `train` 的严格子集；
- 验证集：884 条；与 `train25` 的 group 重叠为 **0**；与三个官方 test 无 sample ID 重叠；
- 图像：2,872 张 canonical PNG（白底黑字、灰度 L 模式，均值 >128）；**不要反转、二值化、裁剪或缩放后再写入新数据**，按原图交给已有 `load_image` 与 processor 处理；
- 训练/验证数据的标签均为 CROHME 目标 LaTeX；
- 输入包内的 `sft_e4/audit.json` 记录 `counts={train25:1988,val:884}`、图像 SHA 全部匹配、prompt 为共享 P6。

---

## 3. 环境、硬件与禁止事项

### 3.1 环境要求

优先使用你训练当前 M3 时的同一个 `agent` 环境（此前实测记录）：

| 项 | 要求版本 |
| --- | --- |
| Python | 3.11.x（原环境 3.11.16） |
| torch | 2.9.1+cu128 |
| transformers | 5.17.0 |
| peft | 0.21.0 |
| trl | 1.14.0 |
| datasets | 5.0.1 |
| accelerate | 1.15.0 |
| GPU | 单卡 NVIDIA A10 24GB 或更大显存；可用显存建议 ≥15 GiB |
| CUDA 可见 GPU | 只使用用户授权/空闲的 GPU，不占用他人正在使用的卡 |

如果环境版本与 M3 训练环境不同，**先停下来向用户说明**；不要自行升级/降级全局环境。不要修改系统 CUDA/驱动，不使用 `sudo`，不终止或修改其他用户的进程。

### 3.2 严格禁止事项

1. **不要**自行重新划分训练/验证集；不要用你方 `data/bttr/train` 或你方 `data/processed/train.jsonl` 重新采样 25%；必须使用本输入包的 `e4_25_train.jsonl` / `e4_25_val.jsonl`。
2. **不要**使用 CROHME test2014/2016/2019、项目 photo_test（E2/E2-B）、E5 退化集进行训练、选 checkpoint、调参或报告结果；这些只由项目组统一评测。
3. **不要**更换 prompt、更改 LoRA rank/alpha/dropout/target modules、解冻视觉编码器或 Merger、更改 `max_len`/图像像素预算/学习率/epoch 数/有效 batch/seed。
4. **不要**训练 100% 臂；不要触碰或覆盖现有 M3 adapter（`cv_bundle/model/`）。
5. **不要**在显存不足时擅自改大/改小有效 batch、改精度或截断序列；遇到 OOM 按 §7 的受控 fail-safe 处理。
6. **不要**在官方测试集或真实照片集上做任何推理、筛样或调参；本次只允许在 `e4_25_val.jsonl` 上做监控与选模。
7. 不要将 adapter 权重以外的优化器状态（大文件）放入最终交付 zip；只交付 adapter 文件、日志和元数据。

---

## 4. 训练协议（必须逐项一致）

| 项目 | 必须值 |
| --- | --- |
| 实验 ID / 角色 | `E4-25-Qwen3VL-LoRA` / 探索性单臂 |
| 基座模型 | `Qwen/Qwen3-VL-4B-Instruct`，revision `ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| 基座配置文件校验 | `$BASE_MODEL/config.json` SHA256 应为 `edac7703329133edfc53e46ac0081835144c99d7eebf28b71c732694d435224d`；`preprocessor_config.json` 应为 `27225450ac9c6529872ee1924fcb0962ff5634834f817040f444118116f4e516`；若不同，停止并回报 |
| Prompt | `prompt_p6.txt` 的 5 行英文指令；`.strip()` 后 SHA256 `1dcee5c1593d79c9a6e496c45cd69e6d14f61816d21d6f28bcbe665c97f5517f` |
| 训练数据 | `e4_25_train.jsonl`：1,988 条；SHA `248c817a...` |
| 验证数据 | `e4_25_val.jsonl`：884 条；SHA `988c5bbd...` |
| 数据预处理 | canonical PNG 原图（白底黑字 L 图），不反转、不二值化；由模型 processor 处理 |
| 图像像素预算 | `min_pixels=65536`（64×32×32），`max_pixels=262144`（256×32×32） |
| LoRA 方法 | PEFT LoRA，`peft_type=LORA`，`task_type=CAUSAL_LM` |
| LoRA 超参 | `r=16`，`lora_alpha=32`，`lora_dropout=0.05` |
| LoRA 目标模块 | 正则 `.*language_model\..*\.(q_proj\|k_proj\|v_proj\|o_proj\|gate_proj\|up_proj\|down_proj)$`，**仅语言模型**；视觉编码器与 Merger 冻结 |
| 可训练参数断言 | 必须为 **33,030,144 个可训练参数、504 个 LoRA 张量**；所有可训练参数名必须同时含 `lora` 与 `language_model`；不满足立即停止 |
| Epoch 数 | **固定 3 epochs**；不要因 25% 数据步数少而增加 epoch，不要早停 |
| 全局有效 batch | **32**；推荐单卡 `per_device_train_batch_size=8`、`gradient_accumulation_steps=4` |
| 优化器 | AdamW，`learning_rate=1e-4`，cosine 调度，warmup 比例 3% |
| 序列/精度 | `max_len=512`，BF16，gradient checkpointing，SDPA，无数据增强 |
| 随机种子 | `seed=42` |
| 预期优化步数 | 约 **189** 步（1,988 条 / bs8 = 249 micro-batches/epoch，ceil(249/4)=63 optimizer steps/epoch × 3）；以 `trainer_state.json` 中实际值为准并写入元数据 |
| 恢复训练 | 从干净输出目录开始，不使用 `--resume`，不加载旧 checkpoint |

> **固定 Epoch 而非固定 Step**：本实验沿用 M3 的 3 epochs 设置；由于数据量变为 25%，优化步数自然减少（约 189 vs 原 M3 的 771）。不要在 25% 数据上人为增加到 771 步，否则会改变实验定义。

---

## 5. 执行步骤（按顺序）

### Step 1：设置变量并校验输入包

```bash
export E4_WORK=/path/to/e4_work
export E4_INPUT="$E4_WORK/E4_25_input_bundle"
export PY=/path/to/your/conda/env/agent/bin/python       # 你训练 M3 使用的 Python
export CV_BUNDLE=/path/to/CogniVerse/cv_bundle             # 含 scripts/train_lora.py 与 scripts/infer.py
export BASE_MODEL=/path/to/models/Qwen3-VL-4B-Instruct    # 与 M3 相同的基座快照
export E4_OUT="$E4_WORK/outputs_e4_25"
export E4_GPU=0                                            # 改成实际空闲且获授权的 GPU 编号

mkdir -p "$E4_WORK"
unzip -q /path/to/E4_25_input_bundle.zip -d "$E4_WORK"
cd "$E4_INPUT"
sha256sum -c CHECKSUMS.sha256
```

### Step 2：启动前数据与环境检查

```bash
cd "$E4_INPUT"

# 2.1 数据计数与 schema
$PY - <<'PY'
import json, os
root = os.getcwd()
train = [json.loads(l) for l in open("e4_25_train.jsonl", encoding="utf-8") if l.strip()]
val = [json.loads(l) for l in open("e4_25_val.jsonl", encoding="utf-8") if l.strip()]
assert len(train) == 1988 and len(val) == 884, (len(train), len(val))
assert len({r["id"] for r in train}) == 1988 and len({r["id"] for r in val}) == 884
for r in train + val:
    assert set(r) >= {"id", "image", "gt"}, r.keys()
    assert os.path.isfile(r["image"]), r["image"]
print("DATA_OK", len(train), len(val))
PY

# 2.2 prompt 与基座校验
$PY - <<'PY'
import hashlib, json, os
from pathlib import Path
p = Path("prompt_p6.txt").read_text(encoding="utf-8").strip()
assert hashlib.sha256(p.encode()).hexdigest() == "1dcee5c1593d79c9a6e496c45cd69e6d14f61816d21d6f28bcbe665c97f5517f"
base = Path(os.environ["BASE_MODEL"])
assert hashlib.sha256((base/"config.json").read_bytes()).hexdigest() == "edac7703329133edfc53e46ac0081835144c99d7eebf28b71c732694d435224d"
assert hashlib.sha256((base/"preprocessor_config.json").read_bytes()).hexdigest() == "27225450ac9c6529872ee1924fcb0962ff5634834f817040f444118116f4e516"
cfg=json.loads((base/"config.json").read_text())
assert cfg.get("architectures")==["Qwen3VLForConditionalGeneration"]
print("PROMPT_BASE_OK")
PY

# 2.3 环境版本（必须与你训练 M3 时的环境一致）
$PY - <<'PY'
from importlib.metadata import version
for p in ("torch", "transformers", "peft", "trl", "datasets", "accelerate"):
    print(p, version(p))
PY

# 2.4 GPU 状态：只使用空闲且获授权的卡，不要终止/修改其他用户进程
nvidia-smi --query-gpu=index,name,memory.total,memory.free,utilization.gpu --format=csv
```

如任一项失败：**停止，不要开始训练**，把命令输出与错误回报给用户。若 GPU 显存不足或卡被占用，等待或请求用户指定空闲 GPU；禁止抢占他人进程。

### Step 3：可选 smoke（强烈建议，确认数据与脚本联通；不覆盖正式输出）

```bash
cd "$E4_INPUT"
CUDA_VISIBLE_DEVICES=$E4_GPU $PY "$CV_BUNDLE/scripts/train_lora.py" \
  --train "$E4_INPUT/e4_25_train.jsonl" \
  --val "$E4_INPUT/e4_25_val.jsonl" \
  --prompt-file "$E4_INPUT/prompt_p6.txt" \
  --model "$BASE_MODEL" \
  --out "$E4_WORK/e4_smoke_check" \
  --smoke --bs 2 --accum 1 --max-len 512 \
  --min-pixels 65536 --max-pixels 262144 --lora-r 16 \
  2>&1 | tee "$E4_WORK/e4_smoke_check.log"
```

Smoke 只验证 50 条样本、20 step 是否可运行；它写入 `$E4_WORK/e4_smoke_check/`，不影响正式 `$E4_OUT`。若 smoke 失败，停止并回报。

### Step 4：正式训练（唯一允许的正式训练命令）

推荐**单卡**运行（与你训练 M3 时相同：单卡 A10，`bs=8 × accum=4`）。在启动前确认 `$E4_OUT` 不存在或为空目录；不要复用旧输出。

```bash
cd "$E4_INPUT"
rm -rf "$E4_OUT"                       # 仅清理本实验自己的空/旧输出；确认路径无误后执行
mkdir -p "$E4_OUT"

CUDA_VISIBLE_DEVICES=$E4_GPU $PY "$CV_BUNDLE/scripts/train_lora.py" \
  --train "$E4_INPUT/e4_25_train.jsonl" \
  --val "$E4_INPUT/e4_25_val.jsonl" \
  --prompt-file "$E4_INPUT/prompt_p6.txt" \
  --model "$BASE_MODEL" \
  --out "$E4_OUT" \
  --epochs 3 --bs 8 --accum 4 \
  --lr 1e-4 --warmup 0.03 --max-len 512 \
  --min-pixels 65536 --max-pixels 262144 --lora-r 16 \
  2>&1 | tee "$E4_WORK/e4_25_train_stdout.log"
```

**关于多卡**：优先单卡。若只能使用 2 张卡，必须保证**全局有效 batch 仍为 32**，例如 `torchrun --nproc_per_node=2 scripts/train_lora.py ... --bs 4 --accum 4`（2×4×4=32）；不允许在多卡下保持 `bs=8` 导致全局 batch 64。多卡时必须在 `e4_run_manifest.json` 中记录 `world_size=2`、每卡 bs、accum 和实际全局 batch。不要使用两张以上卡或更改 `max_len`。

**关于已有脚本参数**：你现有 `train_lora.py` 的默认值 `--bs 4 --accum 4 --max-len 1024` 与本实验不同，**必须显式传入上例中的参数**（尤其 `--bs 8 --accum 4 --max-len 512`）。脚本内部的 `patch_vision_patch_embed`、`VisionSFTCollator`、`target_modules` 正则、`lora_alpha=2*args.lora_r`、`seed=42` 必须保持你训练 M3 时的版本；若你改过脚本，请记录 `train_lora.py` 的 SHA256。

训练日志开头应看到类似：

```text
[train] 可训参数 33.0M，共 504 个张量，非 LoRA/非语言模型参数: 0
```

如可训练参数不是 **33,030,144 / 504 张量**，或出现非 LoRA/非语言模型参数，立即停止，不要继续训练。

### Step 5：训练后产物完整性检查

训练结束后应存在：

- `$E4_OUT/lora_final/`：最终 adapter（epoch 3）；应含 `adapter_config.json` 与 `adapter_model.safetensors`（或 `.bin`）；
- `$E4_OUT/lora_run/checkpoint-*`：3 个 epoch checkpoint（目录名中的 step 可能为 63/126/189 或相近；以实际为准），每个目录中应含 `adapter_config.json`、`adapter_model.safetensors`（或 `.bin`）、`trainer_state.json`、优化器状态等；
- 检查 `lora_final/adapter_config.json`：`peft_type=LORA`，`r=16`，`lora_alpha=32`，`lora_dropout=0.05`，`target_modules` 与 M3 一致；
- 运行一个轻量 adapter 参数检查（不加载基座）：

```bash
$PY - <<'PY'
import json, struct, glob, os
root = os.environ.get("E4_OUT")
assert root, "set E4_OUT first"
paths = [os.path.join(root, "lora_final", "adapter_model.safetensors")]
dirs = sorted(glob.glob(os.path.join(root, "lora_run", "checkpoint-*")))
assert len(dirs) == 3, dirs
for d in dirs:
    p = glob.glob(os.path.join(d, "adapter_model.safetensors"))
    assert p, f"adapter_model.safetensors missing in {d}"
    paths.append(p[0])
for p in paths:
    with open(p, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        h = json.loads(f.read(n))
    keys = [k for k in h if k != "__metadata__"]
    total = 0
    for k in keys:
        c = 1
        for x in h[k]["shape"]: c *= x
        total += c
    assert len(keys) == 504, (p, len(keys))
    assert total == 33030144, (p, total)
    assert all(("lora_A" in k or "lora_B" in k) and "language_model" in k for k in keys), p
    print(os.path.relpath(p, root), "tensors=", len(keys), "params=", total)
print("ADAPTER_CHECK_OK")
PY
```

### Step 6：对 3 个 epoch checkpoint 在 val884 上推理并选模

使用你现有的 `infer.py`，从 `$E4_INPUT` 目录运行（使相对图片路径可解析），对每个 checkpoint 生成验证预测。不要使用官方 test 或真实照片集。

```bash
cd "$E4_INPUT"
mapfile -t CKPTS < <(ls -d "$E4_OUT"/lora_run/checkpoint-* | sort -V)
test "${#CKPTS[@]}" -eq 3 || { echo "需要恰好 3 个 checkpoint"; exit 1; }

for i in 1 2 3; do
  CKPT="${CKPTS[$((i-1))]}"
  echo "[E4] epoch $i adapter: $CKPT"
  CUDA_VISIBLE_DEVICES=$E4_GPU $PY "$CV_BUNDLE/scripts/infer.py" \
    --data "$E4_INPUT/e4_25_val.jsonl" \
    --out "$E4_WORK/val_preds_epoch${i}.jsonl" \
    --model "$BASE_MODEL" \
    --adapter "$CKPT" \
    --prompt-file "$E4_INPUT/prompt_p6.txt" \
    --batch 8 --max-new-tokens 256 \
    --min-pixels 65536 --max-pixels 262144 \
    2>&1 | tee "$E4_WORK/val_infer_epoch${i}.log"
  $PY "$E4_INPUT/tools/score_e4_val.py" \
    --gold "$E4_INPUT/e4_25_val.jsonl" \
    --pred "$E4_WORK/val_preds_epoch${i}.jsonl" \
    --out "$E4_WORK/val_metrics_epoch${i}.json"
done
```

如果三个 checkpoint 目录中的 epoch 顺序不明确，请按 checkpoint 的 `global_step`/`epoch` 字段（查看 `trainer_state.json`）确认，分别在 `e4_run_manifest.json` 中记录每个 epoch 对应的 checkpoint 目录名。

**选模规则（预先固定）**：

1. 主指标：`val_metrics_epoch{1,2,3}.json` 中的 `norm_em`（项目层 A `latex-v2-strict` 规范化精确匹配，`score_e4_val.py` 计算）；
2. 取 `norm_em` 最高者；若并列，取 `eval_loss` 更低者（`trainer_state.json` 中的验证损失）；再并列取 epoch 更大者；
3. 将选中 epoch 的 adapter 复制到交付目录 `adapter/selected/`；同时保留 `epoch1/`、`epoch2/`、`epoch3/` 三个 adapter 副本；
4. 注意：`score_e4_val.py` 是选模辅助脚本，未包含 KaTeX 渲染状态检查；项目组会用官方 runner 在 val884 上复核并确定最终报告值。不要因为选模结果与预期不同而改超参或重训。

若 `infer.py` 因显存/环境错误失败：请记录完整日志并回报；不要改用其他推理设置（如更改 batch 之外的最小像素、最大像素、prompt、max tokens）来规避。

### Step 7：打包交付

创建 `E4_25_delivery/`（不要放优化器状态）：

```text
E4_25_delivery/
├── README.md
├── adapter/
│   ├── selected/              # 选中的 adapter：adapter_config.json + adapter_model.safetensors
│   ├── epoch1/                # 第 1 个 epoch adapter（只放 adapter_config.json + adapter_model.safetensors）
│   ├── epoch2/
│   └── epoch3/
├── logs/
│   ├── train_stdout.log
│   ├── e4_smoke_check.log     # 若运行了 smoke
│   ├── val_infer_epoch1.log ... val_infer_epoch3.log
│   ├── trainer_state_epoch1.json ... trainer_state_epoch3.json  # 从 checkpoint 复制
│   └── val_metrics_epoch1.json ... val_metrics_epoch3.json
├── val_predictions/
│   ├── epoch1.jsonl
│   ├── epoch2.jsonl
│   └── epoch3.jsonl
└── metadata/
    ├── e4_run_manifest.json
    ├── prompt_p6.txt
    └── checksums.sha256
```

**不要复制** `checkpoint-*/optimizer.pt`、`scheduler.pt`、`rng_state.pth` 等大文件。adapter 只交付 `adapter_config.json` 与 `adapter_model.safetensors`（如为 `.bin` 请同时说明，但 PEFT 可加载；优先确保 `adapter_model.safetensors`）。

`metadata/e4_run_manifest.json` 按以下字段填写（所有数值必须来自真实日志/命令输出，不得估算或补造）：

```json
{
  "schema": "cogniverse-e4-25-lora-delivery-v1",
  "run_id": "E4-25-Qwen3VL-LoRA",
  "role": "exploratory_25pct_single_arm",
  "created_at": "2026-12-XXTHH:MM:SS+08:00",
  "operator": "同伴/Agent 标识",
  "base_model": {
    "model_id": "Qwen/Qwen3-VL-4B-Instruct",
    "revision": "ebb281ec70b05090aa6165b016eac8ec08e71b17",
    "path": "/path/to/models/Qwen3-VL-4B-Instruct",
    "config_sha256": "edac7703329133edfc53e46ac0081835144c99d7eebf28b71c732694d435224d"
  },
  "prompt": {
    "version": "P6",
    "file": "prompt_p6.txt",
    "sha256_file": "458a172c966d763f0a73dc763e05789d85374788b22a283b49f91fe6c31d5754",
    "sha256_stripped": "1dcee5c1593d79c9a6e496c45cd69e6d14f61816d21d6f28bcbe665c97f5517f"
  },
  "data": {
    "train_file": "e4_25_train.jsonl",
    "train_sha256": "248c817aa6f420ba7bc5114557b73189201e97166913d8ce9af7533a9fed6eaf",
    "train_rows": 1988,
    "val_file": "e4_25_val.jsonl",
    "val_sha256": "988c5bbd568104101054fe6b07a7cf6121b0e881bbf80f1a50ad36ac2aeada74",
    "val_rows": 884,
    "manifest_train25_sha256": "eece345d17ad0d2f649b9895d37ab2f2f5822f1e3b57f6d3010d4685e326a67e",
    "manifest_val_sha256": "65812ed394771af36e07cea07faf4d76da92beeddcdd17ccad8c25f7a1bda79c",
    "audit_sha256": "755e7313cb46d459959ba029c7b89ce235e2a4567064d44e4a798c208a6754a2"
  },
  "hyperparameters": {
    "lora_r": 16, "lora_alpha": 32, "lora_dropout": 0.05,
    "target_modules": ".*language_model\\..*\\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$",
    "epochs": 3, "global_effective_batch": 32,
    "per_device_train_batch_size": 8, "gradient_accumulation_steps": 4, "world_size": 1,
    "learning_rate": 1e-4, "lr_scheduler_type": "cosine", "warmup_ratio": 0.03,
    "max_len": 512, "min_pixels": 65536, "max_pixels": 262144,
    "precision": "bf16", "gradient_checkpointing": true, "attn_implementation": "sdpa", "seed": 42
  },
  "training": {
    "script": "/path/to/cv_bundle/scripts/train_lora.py",
    "script_sha256": "<实际值>",
    "command": "<实际完整命令>",
    "trainer_state_files": ["logs/trainer_state_epoch1.json", "..."],
    "total_optimizer_steps": 189,
    "train_runtime_s": 0.0,
    "train_loss_first": 0.0,
    "train_loss_last": 0.0,
    "eval_loss_epoch1": 0.0, "eval_loss_epoch2": 0.0, "eval_loss_epoch3": 0.0,
    "peak_allocated_mib": 0.0, "peak_reserved_mib": 0.0
  },
  "validation": {
    "metric": "layer_A_latex-v2-strict_norm_em_on_val884",
    "epoch1": {"checkpoint": "checkpoint-63", "val_norm_em": 0.0, "val_ser": 0.0, "val_ned": 0.0},
    "epoch2": {"checkpoint": "checkpoint-126", "val_norm_em": 0.0, "val_ser": 0.0, "val_ned": 0.0},
    "epoch3": {"checkpoint": "checkpoint-189", "val_norm_em": 0.0, "val_ser": 0.0, "val_ned": 0.0},
    "selected_epoch": 3,
    "selection_rule": "highest val_norm_em; tie -> lower eval_loss; tie -> later epoch"
  },
  "environment": {
    "python": "3.11.x", "torch": "2.9.1+cu128", "transformers": "5.17.0", "peft": "0.21.0",
    "trl": "1.14.0", "datasets": "5.0.1", "accelerate": "1.15.0",
    "gpu_name": "NVIDIA A10", "gpu_count": 1
  },
  "artifacts": {
    "selected_adapter_sha256": "<sha256>",
    "epoch1_adapter_sha256": "<sha256>",
    "epoch2_adapter_sha256": "<sha256>",
    "epoch3_adapter_sha256": "<sha256>"
  },
  "notes": "无；如有异常请详细记录"
}
```

在交付目录生成 `metadata/checksums.sha256`（对 `E4_25_delivery/` 内除自身外所有文件），并将整个目录压缩成 `E4_25_delivery.zip`。**不要**把输入包或你的大型优化器 checkpoint 再次放入交付包。

---

## 6. 交付前验收清单（必须全部通过）

- [ ] 输入包 `sha256sum -c CHECKSUMS.sha256` 全部 OK；`e4_25_train.jsonl` 1,988 行、`e4_25_val.jsonl` 884 行，图片路径全部存在。
- [ ] Prompt 文件 SHA 为 `458a172c...`（文件）或 `1dcee5c1...`（strip 后）；未修改 prompt。
- [ ] 基座 `config.json` SHA 为 `edac...`，revision 为 `ebb281ec...`；使用与 M3 相同的快照。
- [ ] 训练启动日志显示可训练参数 **33,030,144**、**504** 个张量，非 LoRA/非语言模型参数为 0。
- [ ] 训练使用 **3 epochs**、全局有效 batch **32**、LR `1e-4`、cosine、warmup 3%、max_len 512、min_pixels 65536、max_pixels 262144、seed 42；日志无 NaN、无异常中断。
- [ ] 训练实际优化步数已记录在 `e4_run_manifest.json`（预计约 189；以日志为准，不要照抄示例）。
- [ ] 3 个 epoch 的 adapter 均已从 checkpoint 中提取；每个 adapter 仅含 `adapter_config.json` 与 `adapter_model.safetensors`；每个 adapter 的 safetensors 张量数 504、元素总数 33,030,144。
- [ ] 3 个 epoch 的 val884 推理结果均为 884 条且 sample ID 与 `e4_25_val.jsonl` 完全一致（无缺失/重复）；`val_metrics_epoch{1,2,3}.json` 已生成。
- [ ] `selected/` 已按固定选模规则复制；`metadata/e4_run_manifest.json` 无 TODO/占位符，所有 SHA 与文件一致。
- [ ] 交付 zip 不包含优化器状态、不包含官方 test/photo_test/E5 预测，不包含或覆盖现有 M3 权重。
- [ ] 最终向项目组报告：delivery zip 路径、zip SHA256、selected epoch、三个 epoch 的 val884 Norm-EM、是否有任何异常。

---

## 7. 常见问题与停止条件

| 情况 | 正确处理 |
| --- | --- |
| GPU 忙/显存不足 | 等待空闲或请求用户指定可用卡；不得终止/修改他人进程；不得自行改用未授权 GPU |
| 启动时 OOM | 首选单卡 `bs=4, accum=8`（全局有效 batch 仍为 32），并在 manifest 记录实际 `bs/accum`；仍 OOM 则停止并回报，不得改 max_len/pixels/precision 规避 |
| `trainable` 数量不是 33,030,144/504 | 立即停止；检查基座、`target_modules`、peft 版本与脚本，不要带病训练 |
| 找不到图片 | 确认你在 `$E4_INPUT` 目录运行或已正确重写 JSONL 的 `image` 绝对路径；不要更动标签/样本集合 |
| prompt 或基座 hash 不匹配 | 停止并回报；不要擅自替换模型或 prompt |
| 训练中途异常中断 | 记录日志与已保存 checkpoint；不要直接 `--resume` 续跑到混合状态，先回报由用户/项目组确认 |
| val 推理或评分失败 | 保存失败日志；不要改成官方 test 上试跑，也不要修改输入数据 |
| 选模指标与预期差异大 | 不得回头改超参重训；按 §5 Step 6 的固定规则记录并如实交付 |

---

## 8. 项目组收到后的处理

项目组收到交付后，将：

1. 校验 zip/文件 SHA 与 `e4_run_manifest.json`；
2. 用统一 runner/scorer 在 **E1 test2014/2016/2019、E2 490、E2-B 210** 上评测三个 epoch adapter（并在 val884 上复核选模）；
3. 将 E4-25 结果与现有 M3 参考线、M2 零样本和 M1 BTTR 对比，写入 E4 探索性实验报告；
4. 报告中将明确：E4-25 是 25% 冻结训练子集、固定 3 epochs 的探索性单臂；不训练 100% 对照臂；现有 M3 为参考线而非严格嵌套 100% 对照。

**交付后无需你运行官方 test/真实照片评测**；如你愿意额外做只读 val884 评测也可以，但不得改动数据/协议，且不得把其结果作为官方测试成绩。项目组会以自己冻结的统一评测为准。
