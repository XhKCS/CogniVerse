# BTTR 结果示例（Phase 2 过拟合检查点）

**这份报告展示的是 Phase 2 的“有界过拟合”检查点，不是正式基线，也不是论文复现结果。** 目的是证明 manifest 数据层、原版 BTTR 前向/反向、双向 beam 解码、checkpoint 保存重载和统一 runner 在真实 GPU 上形成闭环。

## 1. 这批结果是在什么训练状态下得到的

| 项目 | 实际值 |
| --- | --- |
| 阶段 | Phase 2 小样本过拟合（pipeline verification） |
| 训练样本 | 49 条内部 train 样本（48 条按长度分层抽取 + 1 条超 320k 像素图） |
| 验证样本 | 16 条内部 val 样本，按长度分层抽取，seed 42；未参与训练 |
| 模型 | 原版 BTTR，6,375,425 参数，随机初始化 |
| 优化器 | 上游 Adadelta，lr=1.0，eps=1e-6，weight_decay=1e-4 |
| 调度器 | ReduceLROnPlateau，factor=0.1，监控内部 val `val_norm_em` |
| batch | micro-batch ≤8（实测均值 6.125），梯度累积 1 |
| 精度 | FP32 |
| 训练量 | 4,000 个优化器步；`max_steps` 停止；trainer epoch 计数 502 |
| 训练损失 | 首步 4.94；最后记录 epoch 均值 0.0031；EMA 末值 0.0041 |
| 训练显存 | 峰值 allocated 5,159 MiB / reserved 6,256 MiB（A100 80GB，GPU 0） |
| 训练耗时 | 4 次训练调用（1 次初始 + 3 次 resume）合计约 8 分钟（93.6 + 70.2 + 128.0 + 185.3 s） |
| checkpoint | `final.ckpt`，SHA256 `800575c16912e6eae182a148853c868b41cdbc31d4ad3f87341ed4709cc41dbc` |
| 解码 | 上游双向 beam search，`beam_size=10`、`max_len=200`、`alpha=1.0`，batch=1 |
| 评测 | Phase 1 统一 runner + `latex-v1` + KaTeX 0.19.1 / Node 22.22.1；数据指纹 `d0def5f1…e04ae` |
| 产物 | `.cache/phase2/overfit-48-201109/`、`.cache/phase2/overfit-eval/`、`reports/phase2/` |

训练曲线：[`bttr_overfit_curve.png`](../../reports/phase2/bttr_overfit_curve.png)。  
示例拼图：[`bttr_overfit_examples.png`](../../reports/phase2/bttr_overfit_examples.png)。

> 说明：`best-*.ckpt` 按 val Norm-EM 选的是第 9 epoch 的 checkpoint（当时 val 仍为 0）；为展示“训练集记忆”使用了训练结束时的 `final.ckpt`。正式基线应使用内部 val 选出的 best checkpoint，而不是这个 overfit final。

## 2. 指标

| Split | N | Norm-EM | Raw EM | SER | NED | Render | Failure | p50 / p95 ms | Peak allocated MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 内部 train 子集（参与训练） | 49 | **40.8%** (20/49) | 40.8% | 0.780 | 0.482 | 100% | 0% | 335 / 494 | 107 |
| 内部 val 子集（未参与训练） | 16 | **0.0%** (0/16) | 0.0% | 1.556 | 0.809 | 100% | 0% | 338 / 491 | 72 |

- 训练损失降到 0.003，但 beam 解码只在 20/49 条训练样本上完全一致。损失与 exact match 的差距是真实的：训练时 dropout 开启、验证时关闭，且 beam 的双向交叉重排会改变最终候选；这不是评测器 bug。训练期 `val_norm_em`（16 条独立 val）在 9 次验证中全部为 0，与 runner 在 val16 上的 0.0 完全一致，说明训练期监控与统一评测口径一致。
- val loss 从 3.54 升到 6.5–6.9，而 train loss 持续下降，是典型的过拟合/记忆现象。因此这批数字**不能**用于说明 BTTR 的泛化能力。
- 所有 65 条输出都可渲染、均为严格格式、无 timeout/error；说明解码和 LaTeX 输出链路正常。
- 时延为统一 runner 的单样本端到端时延（含读图、反相、GPU 前向与双向 beam），已做 2 条 warm-up。显存为 runner 内 `torch.cuda.max_memory_allocated`，不是整卡占用。

## 3. 真实解码样例

拼图见 [`bttr_overfit_examples.png`](../../reports/phase2/bttr_overfit_examples.png)。下列字符串均为 runner 保存的 `raw_output`，未做人工修补。

### 3.1 训练子集中的正确记忆（3 例）

| sample_id | 输入内容 | 预测（raw_output） | 结果 |
| --- | --- | --- | --- |
| `MfrDB3091` | `v_c = v_{c-1}((r-c)/c)` | `v _ { c } = v _ { c - 1 } ( \frac { r - c } { c } )` | 完全一致 |
| `TrainData2_23_sub_95` | 四层嵌套根式 | `\sqrt { 1 + \sqrt { 2 + \sqrt { 3 + \sqrt { 4 } } } }` | 完全一致 |
| `formulaire026-equation008` | 1280×258 的超阈值图 | `\frac { n _ { 1 } } { a _ { 1 } } - \frac { n _ { 2 } } { a _ { 2 } } = \frac { n _ { 1 } - n _ { 2 } } { c }` | 完全一致 |

第三条同时验证了超过上游 320,000 像素阈值的 train 图被保留并成功训练/解码。

### 3.2 训练子集中的错误（1 例）

| sample_id | gold | 预测 | 观察 |
| --- | --- | --- | --- |
| `200922-1017-94` | `\int I d a` | `\int C d s` | 结构正确，字母识别错误 |

### 3.3 独立内部 val 上的错误（4 例）

val16 的 16 条全部错误，以下是代表性样例：

| sample_id | gold | 预测 | 观察 |
| --- | --- | --- | --- |
| `MfrDB0992` | `1 + 6` | `3 ^ { 2 } - 1 = 8` | 输出训练集中见过的另一条公式 |
| `MfrDB2480` | `\frac { 2 5 } { 3 + 1 }` | `\frac { x ^ { 4 } } { 2 ^ { 3 } } - ( \frac { 2 } { x } ) ^ { - 4 }` | 完全套用记忆模板 |
| `MfrDB2850` | `\lim_{n\to\infty} \frac{n!}{\sqrt{2\pi n}(n/e)^n} = 1` | `\frac { n _ { 1 } } { a _ { 1 } } - \frac { n _ { 2 } } { a _ { 2 } } = \frac { n _ { 1 } - n _ { 2 } } { c }` | 套用记忆模板，未识别极限结构 |
| `MfrDB3341` | `E = E_k + E_p` | `[ i - F ]` | 输出训练集中另一条短公式 |

这些 val 错误集中复现少数训练公式，进一步说明当前 checkpoint 处在“记忆少数模板”的状态，而不是学会了通用识别。

## 4. 复现命令

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse

# 训练（已完成；此处为实际入口）
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.training.bttr_train \
  --config configs/bttr.yaml --device cuda:0 \
  --output .cache/phase2/overfit-48-201109 \
  --subset-train 48 --include-id crohme_officialtrain_formulaire026-equation008 \
  --subset-val 16 --batch-size 8 --grad-accum 1 --max-epochs 1000 --max-steps 4000 \
  --val-every 250 --val-beam-size 5 --val-max-len 200 --early-stopping false

# 用 overfit final checkpoint 在 49 条 train 子集上推理
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact .cache/phase2/overfit-48-201109/checkpoints/final.ckpt \
  --config configs/bttr.yaml --device cuda:0 --split train \
  --sample-id <49 个 sample_id> --output .cache/phase2/overfit-eval/train49-s4000 \
  --purpose smoke --warmup 2

# 评分
CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run .cache/phase2/overfit-eval/train49-s4000 \
  --output .cache/phase2/overfit-eval/train49-s4000/scored
```

完整 sample_id 列表见 `.cache/phase2/overfit-48-201109/selection.json`；逐样本指标见各 run 的 `scored/sample_metrics.jsonl`；运行元数据见 `run_meta.json`。

## 5. 结论边界

- 这批结果证明：真实 GPU 训练、双向损失、双向 beam 解码、checkpoint 保存/重载、统一 runner 的 `raw_output`/`latex_pred`/`error_code`/`latency`/覆盖率链路可用。
- 这批结果**不**证明 BTTR 的泛化精度，**不**是正式基线，**不**能用于与 Qwen 零样本或 LoRA 比较。
- 正式基线使用 7,951 条内部 train、884 条内部 val、val Norm-EM 选模；运行状态与真实指标见 [Phase 2 记录](../progress/phase2.md)。
- 三个官方测试集（2014/2016/2019）与 `photo_test` 在 Phase 2 中未运行推理。
