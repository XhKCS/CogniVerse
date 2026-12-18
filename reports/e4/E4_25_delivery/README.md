# E4-25-Qwen3VL-LoRA 训练交付与结果说明

- **实验编号**：`E4-25-Qwen3VL-LoRA`（探索性 25% 单臂，固定 3 epochs）
- **交付时间**：2026-12-17（+08:00）
- **执行环境**：conda `agent` 环境（Python 3.11.16 / torch 2.9.1+cu128 / transformers 5.17.0 / peft 0.21.0 / trl 1.14.0 / datasets 5.0.1 / accelerate 1.15.0），单卡 NVIDIA A10（GPU 1）
- **操作规范**：见 `docs/E4_25_training_guide.md`（项目组下发的 v1.0 操作文档，原样附带）

## 1. 关键结果

### 1.1 训练摘要

| 项目 | 值 |
|---|---|
| 训练数据 | `e4_25_train.jsonl`（1,988 条，SHA `248c817a…`） |
| 验证数据 | `e4_25_val.jsonl`（884 条，SHA `988c5bbd…`） |
| 基座 | `Qwen3-VL-4B-Instruct` revision `ebb281ec…`（config SHA `edac7703…` ✓） |
| Prompt | `prompt_p6.txt`（文件 SHA `458a172c…` / strip 后 `1dcee5c1…` ✓） |
| LoRA | r=16, alpha=32, dropout=0.05，仅 language_model 投影（504 张量 / 33,030,144 参数 ✓） |
| 训练配置 | 3 epochs，bs8×accum4（全局有效 batch 32），AdamW lr=1e-4 cosine，warmup 3%，max_len=512，min/max pixels 65536/262144，bf16，gradient checkpointing，sdpa，seed 42 |
| 实际优化步数 | **189**（63 steps/epoch × 3，`trainer_state.json` 确认） |
| 训练耗时 | 1207 s（约 20 分钟，含 3 次 epoch 验证） |
| train_loss | 首个记录 0.39073 → 末个记录 0.03999（全程均值 0.09358，无 NaN/中断） |
| eval_loss | ep1 0.089591 / ep2 0.089589 / ep3 0.096816 |

### 1.2 val884 验证指标与选模

指标口径：项目层 A `latex-v2-strict` 规范化精确匹配（`tools/score_e4_val.py` 辅助评分）。

| epoch | checkpoint | val_norm_em | val_ser | val_ned | eval_loss |
|---|---|---|---|---|---|
| 1 | `checkpoint-63` | 0.738688 | 0.038593 | 0.053966 | 0.089591 |
| 2 | `checkpoint-126` | 0.744344 | 0.040023 | 0.058925 | 0.089589 |
| **3** | `checkpoint-189` | **0.757919** | 0.039308 | 0.056019 | 0.096816 |

**选模结果**：按固定规则（norm_em 最高 → eval_loss 更低 → epoch 更大），选中 **epoch 3（checkpoint-189，val_norm_em = 0.757919）**，已复制到 `adapter/selected/`。三个 epoch 预测均为 884 条且 sample ID 与 `e4_25_val.jsonl` 完全一致（无缺失/重复）。

（说明：上表为选模辅助指标，最终以项目组统一评分器复核为准；本交付未在官方 test / 真实照片集上做任何推理。）

## 2. 包内容

```
E4_25_delivery/
├── README.md                         本文件（训练结果与交付说明）
├── docs/E4_25_training_guide.md      项目组操作规范（原样）
├── scripts/                          相关脚本
│   ├── train_lora.py                 训练脚本（cv_bundle 同源，SHA 1d242e3f…）
│   ├── infer.py                      验证推理脚本（cv_bundle 同源，SHA 4249a6b3…）
│   ├── score_e4_val.py               选模评分脚本（输入包 tools 同源）
│   └── layer_a_latex.py              层 A 规范化实现（输入包 tools 同源）
├── adapter/
│   ├── selected/                     选中的 adapter（= epoch3）
│   ├── epoch1/                       第 1 个 epoch adapter
│   ├── epoch2/
│   └── epoch3/
├── logs/
│   ├── train_stdout.log              正式训练完整日志
│   ├── e4_smoke_check.log            smoke 日志（50 样本 / 20 步）
│   ├── val_infer_epoch{1,2,3}.log    val884 推理日志
│   ├── trainer_state_epoch{1,2,3}.json
│   └── val_metrics_epoch{1,2,3}.json
├── val_predictions/
│   └── epoch{1,2,3}.jsonl            三 epoch 的 val884 预测（各 884 条）
└── metadata/
    ├── e4_run_manifest.json          运行元数据（含全部 SHA 与实际命令）
    ├── prompt_p6.txt                 P6 prompt 原文
    └── checksums.sha256              交付目录内全文件校验和
```

每个 adapter 目录仅包含 `adapter_config.json` 与 `adapter_model.safetensors`（504 张量 / 33,030,144 参数，不含优化器状态）。`adapter_model.safetensors` SHA256：

| adapter | SHA256 |
|---|---|
| selected（= epoch3） | `a06c5c2bb1eca2ea8914af3cc14492faa971afb40b64edbe95f8c687f710d8d8` |
| epoch1 | `2295bedce3ef74ef7d4ab65645b993ac09083c08d13f94344f42071428fe4ae6` |
| epoch2 | `a601838e444e77469250b3d1ea7d588976998fe26661f22a344c7a4b64dff95b` |
| epoch3 | `a06c5c2bb1eca2ea8914af3cc14492faa971afb40b64edbe95f8c687f710d8d8` |

## 3. 运行过程摘要（可复现）

1. 输入包校验：外层 zip SHA `df47d1f4…` ✓；解压后 `sha256sum -c CHECKSUMS.sha256` 2,884 项全 OK；数据 1,988/884、图片齐全。
2. 环境与前置校验：prompt/基座 config/preprocessor SHA 全部匹配；环境版本与 M3 一致。
3. Smoke：50 条样本、20 step，通过（可训参数 33.0M / 504 张量 / 0 违规）。
4. 正式训练（单卡 GPU1，守护进程 setsid+nohup，全程无中断）：
   ```bash
   cd $E4_INPUT
   CUDA_VISIBLE_DEVICES=1 $PY $CV_BUNDLE/scripts/train_lora.py \
     --train e4_25_train.jsonl --val e4_25_val.jsonl \
     --prompt-file prompt_p6.txt --model $BASE_MODEL --out $E4_OUT \
     --epochs 3 --bs 8 --accum 4 --lr 1e-4 --warmup 0.03 --max-len 512 \
     --min-pixels 65536 --max-pixels 262144 --lora-r 16
   ```
5. 3 个 epoch checkpoint 在 val884 上推理 + 评分（`infer.py` batch8 / max_new_tokens 256；`score_e4_val.py`），按固定规则选模。
6. 产物校验：4 份 adapter 全部 504 张量 / 33,030,144 参数；`lora_final` 与 `checkpoint-189` adapter SHA 相同。

## 4. 校验

```bash
cd E4_25_delivery
sha256sum -c metadata/checksums.sha256
```

## 5. 备注

- `peak_allocated_mib` / `peak_reserved_mib`：原 `train_lora.py` 未记录显存峰值，manifest 中如实置 `null`（未估算）。
- 未触碰现有 M3 adapter（`cv_bundle/model/`），未使用官方 test/真实照片集做推理或选模。
- 选模辅助指标不含 KaTeX 渲染检查，项目组复核与最终报告值以项目组统一 runner 为准。
- 如需加载 selected adapter 推理：
  ```bash
  CUDA_VISIBLE_DEVICES=0 python scripts/infer.py \
    --data /path/to/e4_25_val.jsonl --out preds.jsonl \
    --model /path/to/Qwen3-VL-4B-Instruct \
    --adapter adapter/selected \
    --prompt-file metadata/prompt_p6.txt \
    --batch 8 --max-new-tokens 256 \
    --min-pixels 65536 --max-pixels 262144
  ```
