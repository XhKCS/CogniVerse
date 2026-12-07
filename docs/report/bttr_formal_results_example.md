# BTTR 正式基线结果示例（30 epoch，内部 val）

这是 Phase 2 的**正式 BTTR 基线**在**内部验证集**上的真实结果。它只使用冻结的 7,951 条内部 train 训练、884 条内部 val 选模与报告；**没有**运行 CROHME 2014/2016/2019 或 `photo_test`，因此不能与后续官方测试集结果混用，也不宣称复现论文数值。

> Web 端另有照片二值化/宽度上限预处理（`configs/bttr_web.yaml`，`binarize: auto`, `max_width: 450`）；
> 本报告和离线评测使用 `configs/bttr.yaml` 的 `binarize: false`，历史预测不受影响。
> 见 [ADR 010](../decisions/010-bttr-binarization.md)。

训练曲线：[`bttr_formal_curve.png`](../../reports/phase2/bttr_formal_curve.png)  
示例拼图：[`bttr_formal_examples.png`](../../reports/phase2/bttr_formal_examples.png)  
逐样本预测：`results/runs/phase2-bttr-val-b10l200/bttr/predictions.jsonl`  
评分：`results/runs/phase2-bttr-val-b10l200/bttr/scored/metrics.json`

## 1. 训练状态

| 项目 | 实际值 |
| --- | --- |
| 阶段 | Phase 2 正式训练（单卡，非 smoke） |
| 训练 / 验证 | 内部 train 7,951 条；内部 val 884 条；三个官方 test 与 photo_test 未参与 |
| 模型 | 原版 BTTR，6,375,425 参数，随机初始化 |
| 训练轮数 | 30 epoch（epoch 0–29），`global_step=7,830` optimizer updates |
| micro-batch | ≤8（实测均值 7.631），梯度累积 4，有效 batch 30.522 |
| 每 epoch | 1,042 个 micro-batch（261 个 optimizer updates） |
| 优化器 | 上游 Adadelta，lr=1.0，eps=1e-6，weight_decay=1e-4 |
| 调度器 | ReduceLROnPlateau（factor=0.1，mode=max），监控 `val_norm_em`；本 run 未触发降 lr |
| 精度 / seed | FP32 / 42 |
| 设备 | GPU 0，NVIDIA A100 80GB PCIe |
| 训练墙钟 | 8,522 s ≈ 2 h 22 min（含 15 次内部 val，单次 174–224 s） |
| 每 micro-batch 步时 | 均值 0.179 s，p50 0.192 s |
| 训练峰值显存 | allocated 5,979 MiB，reserved 8,940 MiB |
| 选模指标 | 内部 val Norm-EM（`latex-v1`），解码 beam=3 / max_len=120，每 2 epoch |
| best epoch | **epoch 25**，`val_norm_em=0.690045`（610/884） |
| best checkpoint | `checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt` |
| best SHA256 | `ef8987deee0873e2e881325042bb5e3793becdb07c7ea81a23a04160f3b1f70d` |
| last / final | `last.ckpt`（epoch 29）与 `final.ckpt`（精确结束状态） |
| 早停 | 配置 patience=15 次验证；30 epoch 预算先结束，未触发早停 |
| 停止原因 | `COMPLETE`，tmux 日志 `EXIT=0` |

选模过程（内部 val Norm-EM，3/120）：

| epoch | 1 | 3 | 5 | 7 | 9 | 11 | 13 | 15 | 17 | 19 | 21 | 23 | 25 | 27 | 29 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Norm-EM | 0.0045 | 0.0294 | 0.1131 | 0.2262 | 0.3857 | 0.4525 | 0.5068 | 0.5498 | 0.6075 | 0.5713 | 0.6618 | 0.6244 | **0.6900** | 0.6572 | 0.6742 |

val loss 在 epoch 25 为 0.2286，之后 epoch 27/29 为 0.2349/0.2410；Norm-EM 在 epoch 25 后小幅回落。`best-025` 是按预注册指标选出的 checkpoint，而不是最后一轮。

## 2. 内部 val 指标（全量 884 条）

| 解码 | N | Norm-EM | Raw EM | SER | NED | Render | Failure | p50 / p95 ms | Peak allocated / reserved MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 选模 3/120（复现训练期指标） | 884 | **69.00%** (610) | 69.00% | 0.06797 | 0.09296 | 97.74% | 2.26% | 160.5 / 345.8 | 115.6 / 386.0 |
| 冻结最终 10/200 | 884 | **70.02%** (619) | 70.02% | 0.06318 | 0.08570 | 98.30% | 1.70% | 196.3 / 427.3 | 115.6 / 436.0 |

- 3/120 全 val 的 0.69004525 与训练期 best `0.69004524` 完全一致（差异 < 1.1e-8，浮点舍入），说明训练期验证与统一 runner 的数据、mask、反相、解码和 `latex-v1` 口径一致。
- 10/200 比 3/120 高 1.02 个百分点；最终报告以 10/200 为准，同时保留 3/120 作为选模口径。
- 失败分类：3/120 为 19 条 `UNBALANCED_BRACES` + 1 条 `RENDER_SYNTAX`；10/200 为 15 条 `UNBALANCED_BRACES`。失败按 0 分计入 Norm-EM 分母，未从评测中剔除。
- 时延为统一 runner 的单样本端到端时延（读图、反相、GPU 双向 beam），batch=1，已做 1 条 warm-up；不是训练吞吐。
- 显存为 runner 内每样本峰值 allocated 的最大值，不是整卡占用，也不含训练显存。

## 3. 真实解码样例

拼图见 [`bttr_formal_examples.png`](../../reports/phase2/bttr_formal_examples.png)。字符串为 runner 保存的 `raw_output`，未做修补。

### 3.1 正确样例（4 例）

| sample_id | 内容 | 预测（raw_output） | 时延 ms |
| --- | --- | --- | ---: |
| `105_edwin` | 长分式与高次项 | `\frac { b ^ { 2 } c ^ { 2 } - 4 b ^ { 3 } d - 4 a c ^ { 3 } + 1 8 a b c d - 2 7 a ^ { 2 } d ^ { 2 } } { a ^ { 4 } }` | 570.0 |
| `2009213-137-177` | 求和符号 | `\sum P` | 117.2 |
| `127_edwin` | 阶乘 | `n ! - 1` | 156.8 |
| `2009213-137-182` | 根式 | `\sqrt { 9 }` | 110.1 |

这些样例覆盖长分式、求和、阶乘和根式；第一条 56 个 token 仍能完全正确。

### 3.2 错误样例（4 例）

| sample_id | gold | 预测 | 观察 |
| --- | --- | --- | --- |
| `10_em_81` | `\Delta H _ { I }` | `\Delta H _ { 3 }` | 下标手写 `I` 被识别为数字 `3` |
| `10_em_86` | `M \in S` | `n \leq 5` | 符号与关系符同时错误 |
| `10_em_87` | `\sigma \in X` | `\sigma < X` | 关系符 `\in` 被识别为 `<` |
| `10_em_89` | `T \in E` | `T \leq E` | 关系符 `\in` 被识别为 `\leq` |

错误集中在**关系符/相似字形**（`\in` vs `<`/`\leq`、`I` vs `3`），这与 BTTR 的视觉相似性错误模式一致；不是评测器把正确输出误判为错误。后续错误分析可按关系符、上下标、分式结构分组。

### 3.3 超阈值 val 图

`formulaire027-equation007`（2009×183，367,647 px，超过上游 320,000 阈值）在 10/200 下：

- `status=ok`，`error_code=null`，27 个生成 token，时延 447.6 ms，峰值 allocated 115.6 MiB。
- 预测：`x _ { 1 } ^ { 2 } - x _ { i + 1 } ^ { 2 } = x _ { n }`
- gold：`x _ { 1 } ^ { 2 } + \ldots + x _ { i } ^ { 2 } - x _ { i + 1 } ^ { 2 } - \ldots - x _ { j } ^ { 2 } = x _ { n }`
- 结论：该图被保留并成功推理，未因上游 320k 阈值被丢弃；预测漏掉了 `\ldots` 项，计为错误。

## 4. 复现命令

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse

# 正式训练（已完成；入口）
scripts/train_bttr.sh

# best checkpoint 的完整内部 val（冻结 10/200）
CKPT=$PWD/checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact "$CKPT" --config configs/bttr.yaml --device cuda:0 \
  --split val --output results/runs/phase2-bttr-val-b10l200/bttr \
  --purpose smoke --warmup 1

CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/phase2-bttr-val-b10l200/bttr \
  --output results/runs/phase2-bttr-val-b10l200/bttr/scored

# 曲线与示例拼图
MPLCONFIGDIR="$PWD/.cache/matplotlib" PYTHONPATH=src envs/cv-eval/.venv/bin/python \
  scripts/plot_bttr_training.py --run checkpoints/bttr/phase2-main-seed42 \
  --output reports/phase2/bttr_formal_curve.png --loss-scale 4
MPLCONFIGDIR="$PWD/.cache/matplotlib" envs/cv-eval/.venv/bin/python \
  scripts/plot_bttr_examples.py \
  --predictions results/runs/phase2-bttr-val-b10l200/bttr/predictions.jsonl --split val \
  --output reports/phase2/bttr_formal_examples.png
```

## 5. 边界与限制

- 只报告内部 val，不包含官方 test2014/2016/2019 或 photo_test；不得把这组数字写成官方测试精度。
- 30 epoch 是课程预算下的起步规模，不是上游 300 epoch 的等价复现；不宣称达到论文数值。
- 单卡梯度累积与上游 4 卡 DDP 的有效 batch 接近，但优化轨迹非严格等价。
- 选模用 3/120，最终用 10/200；两者差 1.02 个百分点，报告分别列出。
- Norm-EM 是项目 `latex-v1` 词法口径，不是官方结构 ExpRate；SymLG 全量评测仍待后续。
- 失败样本（15 条 `UNBALANCED_BRACES`）计入分母，未剔除；原始输出与预测均保留。
- 本报告不包含 Qwen 零样本或 LoRA 对比，也不包含实拍照片测试。

## 6. 相关产物

| 产物 | 路径 |
| --- | --- |
| 正式 run 元数据 | `checkpoints/bttr/phase2-main-seed42/run_meta.json` |
| 训练 summary / 步迹 | `.../summary.json`、`.../steps.jsonl` |
| 训练 CSV | `.../logs/csv/version_0/metrics.csv` |
| best / last / final | `.../checkpoints/{best-025-006786,last,final}.ckpt` |
| 全 val 预测 / 评分 | `results/runs/phase2-bttr-val-{b3l120,b10l200}/bttr/` |
| 曲线 / 示例 | `reports/phase2/bttr_formal_{curve,examples}.png` |
| 方法文档 | [`bttr_method.md`](bttr_method.md) |
| 过拟合链路检查 | [`bttr_results_example.md`](bttr_results_example.md) |
| Phase 2 记录 | [`../progress/phase2.md`](../progress/phase2.md) |
