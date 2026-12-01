# Phase 2｜BTTR 专用基线训练与验证

日期 2026-11-30（Asia/Shanghai）。范围：BTTR 基线的 manifest 数据层、单卡 Lightning 2 训练/续跑/推理、内部验证与 checkpoint 选择。三个官方测试集与 `photo_test` 不在本阶段运行推理。

方法与源码映射见 [BTTR 方法文档](../report/bttr_method.md)；单卡/选模决策见 [ADR 004](../decisions/004-bttr-phase2-training.md)；正式基线的真实结果见 [BTTR 正式结果示例](../report/bttr_formal_results_example.md)，过拟合链路检查见 [BTTR 过拟合结果示例](../report/bttr_results_example.md)。

## 状态总览

| 项目 | 状态 | 证据 |
| --- | --- | --- |
| 工作区、上游 commit、GPU/磁盘预检 | PASS | 上游 `43cabd4…`；GPU 0 A100 80GB 空闲；GPU 1 为他人 vLLM，未触碰 |
| manifest 数据层（train 7,951 / val 884） | PASS | `src/cogniverse/training/bttr_data.py`；指纹核对 |
| 词表与 OOV | PASS | 110 词 + PAD/SOS/EOS；train/val OOV 均为 0 |
| 白底 PNG → 灰度亮字、零填充、bool mask | PASS | 逐像素反相验证；collate 单测 |
| 超 320k 像素图显式覆盖 | PASS | train/val 各 1 张均保留；[覆盖证据](../../reports/phase2/bttr_oversize_coverage.json) |
| 真实 GPU 小批 forward/backward | PASS | 2 步、loss 有限、峰值 3,863.7 MiB；退出 0 |
| 49 样本有界过拟合 | PASS | 4,000 步，首步 loss 4.94、末 epoch 均值 0.0031；train49 Norm-EM 40.8% |
| 训练 resume（epoch/global step/optimizer/scheduler） | PASS | 多次真实恢复；`resume_log.jsonl` |
| checkpoint 保存重载（原版 `LitBTTR`） | PASS | `LitBTTR.load_from_checkpoint` 参数与 6,375,425 参数一致 |
| CPU 兼容（训练与 GPU checkpoint 推理） | PASS | CPU 3 epoch smoke；GPU-trained checkpoint 在 CPU runner 1/1 |
| 统一 runner 的 raw/latex/error/latency/覆盖率 | PASS | 49/49 与 16/16；`predictions.jsonl`、`scored/` |
| 调度频率与验证频率对齐 | PASS | `val_every=2` 的 2 epoch cadence check 退出 0；一次未对齐失败已修复并记录 |
| 正式训练（30 epoch / 4h 自限） | PASS | `COMPLETE`，30 epoch、7,830 updates、8,522 s；best epoch 25，val Norm-EM 0.6900；日志 `EXIT=0` |
| 正式 best checkpoint 的全内部 val 复评（beam 3/120） | PASS | 884/884；Norm-EM 0.690045，与训练期 best 完全一致 |
| 正式 best checkpoint 的全内部 val 复评（beam 10/200） | PASS | 884/884；Norm-EM 0.700226（619/884）；render 98.30% |
| 正式训练曲线与示例拼图 | PASS | `reports/phase2/bttr_formal_{curve,examples}.png` |
| 官方 test2014/2016/2019 与 photo_test | NOT_RUN | 按阶段边界留给后续冻结评测 |
| 结构 ExpRate（SymLG） | NOT_RUN | Phase 1 仅有合成夹具；本阶段报告项目 Norm-EM |

> 正式训练已完成并使用内部 val 复评；所有最终指标来自真实 predictions + run_meta。三个官方测试集与 photo_test 仍未运行，不得把本页数字写成官方测试精度。

## 环境与预检

| 项目 | 实际值 |
| --- | --- |
| 项目根 | `/data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse` |
| Git | `master`，HEAD `6ebe54d`（`update: phase 1`）；Phase 2 改动未提交 |
| 上游 BTTR | `third_party/BTTR`，commit `43cabd43a3447ed62900182826325bd8810b9238`，checkout 干净 |
| GPU | 0: A100 80GB PCIe，启动前 81,154 MiB free；1: 他人 vLLM 占用，未使用 |
| 驱动/CUDA | 570.124.06 / 12.8；`cv-bttr` torch 2.8.0+cu128 |
| 训练环境 | `envs/cv-bttr/.venv`，CPython 3.12.14，Lightning 2.5.5，torchvision 0.23.0+cu128 |
| 评测环境 | `envs/cv-eval/.venv`；KaTeX 0.19.1；项目 Node 22.22.1 |
| 数据 | `data/manifests/{train,val}.jsonl`；指纹 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae` |
| Phase 2 源码签名 | 正式 run 启动时 `e10efdddd946be2c790706f1326a73529ce345676b7e483819f8d4b67cf737c2`（`reports/phase2/bttr_launch_source.txt`）；结束后仅修复日志缩放并为新 run 增加 `code_sha256`，当前源码 `bea586e2…`，不改变模型/数据/损失/优化器/解码 |
| 磁盘 | `/data` 1.1 TiB 可用；checkpoint 单个约 77 MB |

## 实现

新增：

- `src/cogniverse/training/bttr_batching.py`：面积感知、无丢弃的 batch 规划与长度分层子集。
- `src/cogniverse/training/bttr_data.py`：manifest 数据集、上游 `Batch` collate、`BTTRBatchSampler`、图像 SHA 校验、超限图记录。
- `src/cogniverse/training/bttr_module.py`：`CogniVerseBTTR(LitBTTR)`，内部 val Norm-EM、Adadelta + ReduceLROnPlateau 监控、与上游一致的 hparams 签名。
- `src/cogniverse/training/bttr_train.py`：单 GPU 训练/续跑入口、run_meta/selection/summary/steps 证据、资源监控、Timer/早停/checkpoint。
- `scripts/train_bttr.sh`、`scripts/plot_bttr_training.py`、`scripts/plot_bttr_examples.py`。
- `tests/unit/test_bttr_training.py`（7 项，cv-eval 可运行）、`tests/integration/test_bttr_training.py`（cv-eval 无 torch 时 skip）。

修改：

- `configs/bttr.yaml`：保留上游 model 超参数，新增 `data`/`training` 段、内部 val 选模协议、单卡 batch/累积。
- `README.md`、ADR 002 状态链接、新增 ADR 004。
- 未修改 `third_party/BTTR`；未替换网络、损失或解码。

数据语义：

- canonical PNG 为白底黑字；`ImageOps.invert` 后进入网络，与上游 BMP 逐像素一致（抽查 5 张 `maxdiff=0`，覆盖证据见 JSON）。
- 零填充值 0，bool mask `True` = padding；与上游 `collate_fn` 一致。
- 训练标签 `latex_raw.split()` → 上游词表；内部 train/val OOV 0；未用官方测试标签扩表。
- 超限图：train `formulaire026-equation008`（1280×258，330,240 px）在正式计划中是单样本 batch（batch 1041）；val `formulaire027-equation007`（2009×183，367,647 px）逐样本处理。CPU 前向 + beam 解码已实测，4.58 s，loss 5.85。

## 实际执行与证据

命令在项目根目录执行；日志与证据在 `reports/phase2/` 和 `.cache/phase2/`。

| 命令 / 验证 | 退出码 | 结果 |
| --- | ---: | --- |
| CPU 4 样本 1 epoch 训练 | 0 | train_loss 4.0903，val 2 样本，checkpoint 保存 |
| 同一 run CPU resume 到 3 epoch | 0 | epoch 1→2、global_step 2→6；optimizer/scheduler 恢复 |
| `LitBTTR.load_from_checkpoint` 加载训练 checkpoint | 0 | hparams 12 项与上游一致，6,375,425 参数 |
| CPU 统一 runner + score（1 条 val） | 0 / 0 | 1/1；raw_output、latex_pred、TRUNCATED、latency 429 ms |
| GPU 小批 forward/backward（2 步） | 0 | loss 4.9412；峰值 allocated 3,863.7 MiB / reserved 4,270 MiB |
| 49 样本过拟合（4,000 步，1 次初始 + 3 次 resume） | 0 / 0 / 0 / 0 | 首步 loss 4.94、末 epoch 均值 0.0031；峰值 5,159 MiB；~8 min |
| checkpoint 内 optimizer/scheduler 状态 | 0 | `last.ckpt` epoch 499/step 3985；`final.ckpt` epoch 502/step 4000；Adadelta 362 个 state 张量；ReduceLROnPlateau 完整 state |
| 过拟合 checkpoint 的 train49 runner + score | 0 / 0 | 49/49；Norm-EM 40.8%，SER 0.780，render 100%，p50 335 ms |
| 同一 checkpoint 的独立 val16 runner + score | 0 / 0 | 16/16；Norm-EM 0%，SER 1.556，render 100%，p50 338 ms |
| GPU-trained checkpoint 在 CPU runner | 0 / 0 | 1/1，输出可渲染 |
| `val_every=2` cadence check（2 epoch） | 0 | epoch 1 验证；4 optimizer steps；无调度器缺失错误 |
| `pytest -q`（cv-eval，项目 Node） | 0 | 41 passed，1 skipped（torch 集成测试按设计 skip） |
| cv-bttr 集成断言 | 0 | polarity / collate / sampler / module forward-backward 全部 PASS |

一次失败：最初用 `val_every=10` 过拟合时，`ReduceLROnPlateau` 在每个 epoch 被调用，但 `val_norm_em` 只在验证 epoch 存在，Lightning 抛出 `MisconfigurationException`（退出 1）。修复方式：`scheduler_frequency = val_every_n_epochs`，与上游 `frequency=check_val_every_n_epoch` 对齐；cadence check 与正式 run 均通过。失败日志保留在 `.cache/phase2/overfit-48.log` 的前段。

关键命令：

```bash
# CPU 集成冒烟（4 train / 2 val）
PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python -m cogniverse.training.bttr_train \
  --config configs/bttr.yaml --device cpu --output .cache/phase2/cpu-smoke-<ts> \
  --train-sample-id crohme_officialtrain_101_Fabricio --train-sample-id crohme_officialtrain_101_Frank \
  --train-sample-id crohme_officialtrain_101_Nina --train-sample-id crohme_officialtrain_101_alfonso \
  --val-sample-id crohme_officialtrain_101_edwin --val-sample-id crohme_officialtrain_101_leissi \
  --batch-size 2 --grad-accum 1 --num-workers 0 --max-epochs 1 --val-beam-size 3 --val-max-len 20

# GPU 小批
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python -m cogniverse.training.bttr_train \
  --config configs/bttr.yaml --device cuda:0 --output .cache/phase2/gpu-smoke-<ts> \
  --subset-train 16 --subset-val 4 --batch-size 8 --grad-accum 1 \
  --limit-train-batches 2 --limit-val-batches 2 --max-epochs 1 \
  --val-beam-size 5 --val-max-len 30 --early-stopping false

# 49 样本过拟合（最终 4,000 步；实际经 4 次 resume）
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python -m cogniverse.training.bttr_train \
  --config configs/bttr.yaml --device cuda:0 --output .cache/phase2/overfit-48-201109 \
  --subset-train 48 --include-id crohme_officialtrain_formulaire026-equation008 \
  --subset-val 16 --batch-size 8 --grad-accum 1 --max-epochs 1000 --max-steps 4000 \
  --val-every 250 --val-beam-size 5 --val-max-len 200 --early-stopping false

# 正式训练（tmux 内核）
scripts/train_bttr.sh
```

## 吞吐与预算

| 项目 | 实测 |
| --- | --- |
| 正式 train 计划 | 1,042 micro-batch/epoch，均值 7.631，padded 上限 1,499,445 px |
| 有效 batch | 30.522（micro 8 × 累积 4，取均值） |
| 单步耗时 | 正式 run 0.17–0.20 s/micro-batch（42.8 samples/s） |
| 合成 batch 微基准 | 8×187k=1.5M: 95.7 ms / 5.9 GiB；16×187k=3.0M: 170.4 ms / 11.8 GiB；32×187k=6.0M: 320.4 ms / 23.4 GiB |
| 训练 epoch 实测 | 1,042 × 0.179 s ≈ 187 s（不含验证） |
| 验证成本实测 | 每次全 val 174–224 s（15 次）；训练后期未明显变慢 |
| 正式预算 | 30 epoch、4 h `Timer` 自限；每 2 epoch 全 val（beam 3/120） |
| 实际总耗时/预算 | 8,522 s ≈ 2 h 22 min（30 epoch 含 15 次验证），4 h 自限未触发 |

## 正式训练

- 输出：`checkpoints/bttr/phase2-main-seed42/`
- 启动（实际命令）：

```bash
tmux new-session -d -s cv-bttr-main -c "$PWD" \
  "set -o pipefail; OUTPUT=checkpoints/bttr/phase2-main-seed42 MAX_EPOCHS=30 MAX_TIME_S=14400 NUM_WORKERS=4 \
   scripts/train_bttr.sh 2>&1 | tee reports/phase2/train-main.log; \
   rc=\${PIPESTATUS[0]}; echo EXIT=\$rc | tee -a reports/phase2/train-main.log"
```

- 日志：`reports/phase2/train-main.log`
- 监控：`tail -f reports/phase2/train-main.log`；CSV 在 `checkpoints/bttr/phase2-main-seed42/logs/csv/version_*/metrics.csv`
- 恢复：`scripts/train_bttr.sh --resume`（last）或 `--resume-from .../final.ckpt`（精确）
- 状态：**COMPLETE**，tmux 日志 `EXIT=0`。30 epoch 跑完，未触发早停/时间上限。
- **日志缩放说明（不影响训练）**：梯度累积时 Lightning 传给 `on_train_batch_end` 的 loss 已按 `1/grad_accum` 缩放，因此本 run 的资源监控打印与 `steps.jsonl` 的 train_loss 是真实值的 1/4（epoch 1：0.5586 × 4 = 2.2344，与 CSV 的 `train_loss` 一致）。CSV 与 Lightning 的 epoch 指标是未缩放值；正式曲线以 `--loss-scale 4` 校正展示。监控代码的缩放修复在正式 run 结束后应用（当前源码 `bea586e2…`；修复后 CPU 复核的 step 加权均值 4.75895357 与 CSV 完全一致），不改变模型、数据、损失、优化器或解码，因此不影响正式 run 的任何数值。

| 项目 | 实际值 |
| --- | --- |
| epochs / global step | 30 / 7,830 optimizer updates（31,260 个 micro-batch） |
| best checkpoint / SHA256 | `best-025-006786.ckpt` / `ef8987deee0873e2e881325042bb5e3793becdb07c7ea81a23a04160f3b1f70d` |
| best `val_norm_em`（3/120） | **0.690045**（610/884），epoch 25，step 6,786 |
| 全内部 val Norm-EM（3/120 复评） | **0.690045**（610/884），与训练期 best 一致（差 < 1.1e-8） |
| 全内部 val Norm-EM（10/200 冻结最终） | **0.700226**（619/884） |
| 训练墙钟 / 峰值显存 | 8,522 s（2 h 22 min）/ allocated 5,979 MiB、reserved 8,940 MiB |
| 每 micro-batch 步时 | 均值 0.179 s，p50 0.192 s |
| 内部 val 每次耗时 | 174–224 s（15 次） |
| 停止原因 | `COMPLETE`（30 epoch），tmux `EXIT=0` |

完整逐 epoch 曲线、全 val 指标、时延和真实样例见 [BTTR 正式结果示例](../report/bttr_formal_results_example.md)。选模过程中的 val Norm-EM：epoch 1 0.0045 → 9 0.3857 → 17 0.6075 → 21 0.6618 → 25 **0.6900** → 29 0.6742。

## 产物路径

| 产物 | 路径 |
| --- | --- |
| 正式 run | `checkpoints/bttr/phase2-main-seed42/`（`run_meta.json`、`selection.json`、`summary.json`、`steps.jsonl`、`logs/`、`checkpoints/`） |
| 正式日志 | `reports/phase2/train-main.log`；`EXIT=0` |
| 正式全 val 预测/评分 | `results/runs/phase2-bttr-val-b3l120/bttr/`、`results/runs/phase2-bttr-val-b10l200/bttr/` |
| 正式曲线/示例 | `reports/phase2/bttr_formal_curve.png`、`reports/phase2/bttr_formal_examples.png` |
| 正式全 val 摘要 | `reports/phase2/formal_val_summary.log`、`formal-val-b10l200-score.log` |
| 过拟合 run | `.cache/phase2/overfit-48-201109/` |
| 过拟合推理/评分 | `.cache/phase2/overfit-eval/{train49-s4000,val16-s4000}/` |
| 过拟合曲线/示例 | `reports/phase2/bttr_overfit_{curve,examples}.png` |
| 超限图覆盖 | `reports/phase2/bttr_oversize_coverage.{json,log}` |
| 集成断言 | `reports/phase2/bttr_integration_checks.log` |
| resume 状态证据 | `reports/phase2/bttr_resume_state.{json,log}`、`.cache/phase2/overfit-48-201109/resume_log.jsonl`、`reports/phase2/bttr_formal_epoch3_state.log` |
| 启动源码签名 | `reports/phase2/bttr_launch_source.txt` |
| 正式结果示例报告 | `docs/report/bttr_formal_results_example.md` |
| 过拟合结果示例报告 | `docs/report/bttr_results_example.md` |
| 方法文档 | `docs/report/bttr_method.md` |

## 风险与未完成项

| 项目 | 影响与处理 |
| --- | --- |
| 选模 3/120 vs 最终 10/200 | 已预注册；3/120 全 val 0.690045 与训练期 best 一致；10/200 最终 0.700226，高 1.02 个百分点；报告以 10/200 为准并列出两者 |
| best 在 epoch 25 而非最后 | epoch 27/29 val Norm-EM 回落；`best-025` 为预注册最大指标，`last/final` 保留用于恢复 |
| 单卡累积 vs 4 卡 DDP | 有效 batch 接近但非严格等价；不宣称复现论文数值 |
| 30 epoch 规模 | 是课程预算下的起步训练，不是上游 300 epoch；如实标注训练状态 |
| 过拟合 exact match 平台 | train loss 0.003 时 train49 Norm-EM 40.8%；说明 loss 与 beam exact 不完全同步，报告中分开陈述 |
| `last.ckpt` 是最近验证/epoch 点 | `max_steps` 中途停止时会回退到最近 epoch；精确续跑用 `final.ckpt` |
| 官方结构 ExpRate | 本阶段只报告项目 Norm-EM；SymLG 全量映射仍待后续 |
| 词表来源 | 上游未说明 110 词表的联合数据来源；本项目只使用锁定词表（SHA `5ff645a1…`），train/val OOV 0，未用官方测试标签扩表；这是已知溯源限制 |
| 官方 test / photo_test | 未运行；Phase 2 不做这些集的推理 |

## 下一阶段入口

1. 已完成：best checkpoint `best-025-006786.ckpt` 在完整内部 val 上以 3/120 与 10/200 运行 runner + score；3/120 与训练期 best 完全一致，10/200 为 0.700226。
2. 已完成：`reports/phase2/bttr_formal_curve.png`、`bttr_formal_examples.png`、[正式结果示例报告](../report/bttr_formal_results_example.md)。
3. 冻结 M1 配置后，后续阶段再对 test2014/2016/2019 与 photo_test 做统一评测；不得在本阶段提前查看测试结果调参。
4. VLM 零样本/LoRA 仍按原计划独立环境推进。

```bash
CKPT=checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact "$CKPT" --config configs/bttr.yaml --device cuda:0 \
  --split val --output results/runs/phase2-bttr-val-b10l200/bttr --purpose smoke --warmup 1
CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/phase2-bttr-val-b10l200/bttr \
  --output results/runs/phase2-bttr-val-b10l200/bttr/scored
```
