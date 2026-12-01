# BTTR 方法、源码映射与单卡训练方案

本文档说明 CogniVerse Phase 2 复现的 BTTR 基线：架构、双向训练与搜索、损失、优化器与调度如何对应到锁定的上游源码，以及本项目为 Lightning 2、单张 A100 和冻结 manifest 所做的兼容适配。所有层数、维度和超参数取自 `third_party/BTTR` 在 commit `43cabd43a3447ed62900182826325bd8810b9238` 的实际代码与 `config.yaml`，未从论文转述猜测。

上游来源与许可证见 [third_party/README.md](../../third_party/README.md)。上游代码保持只读；本项目只新增数据层、Lightning 模块子类和训练入口。

## 1. 任务与输入语义

- 输入：单张手写公式图像，输出：保留二维结构的 LaTeX 词元序列。
- 上游 BMP 为黑底亮笔画。冻结的 canonical PNG 是白底黑字，且已逐像素验证为原 BMP 的精确反相（`255 - png == bmp`，见 `reports/phase2/bttr_oversize_coverage.json` 与 Phase 2 记录）。训练与推理都执行 `ImageOps.invert(image.convert("L"))`，因此进入网络的像素与上游一致。
- 批内图像按最大高宽零填充，`mask` 为 bool，`True` 表示 padding。该语义与上游 `collate_fn` 一致；位置编码通过 `~mask` 取有效区域。
- 训练标签使用 `latex_raw.split()`，映射到上游词表 `bttr/datamodule/dictionary.txt`（110 个公式词元 + PAD/SOS/EOS = 113）。内部 train/val 的 OOV 均为 0。
- 统一评测使用 `latex_target` 与 `latex-v1`；BTTR 的原始空格分隔输出保存在 `raw_output`，规范化结果保存在 `latex_pred`。

## 2. 编码器：DenseNet-B

源码：[encoder.py](../../third_party/BTTR/bttr/model/encoder.py)

| 组件 | 实现与配置 | 源码位置 |
| --- | --- | --- |
| DenseNet-B | `growth_rate=24`，每个 dense block 16 层，3 个 block，bottleneck=True，block 内 dropout=0.2 | `DenseNet` L75–123，`_Bottleneck` L15–37 |
| 入口卷积 | 1→48 通道，7×7，stride 2，padding 3，BN + ReLU + 2×2 maxpool | `DenseNet.forward` L125–140 |
| Transition | 1×1 卷积 + BN + ReLU + 2×2 平均池化，通道减半 | `_Transition` L59–72 |
| 输出通道 | 48 + 3×16×24 = 684；三次下采样后总 stride 16 | `out_channels` L111 |
| 特征投影 | 1×1 Conv2d 684→256 + ReLU，LayerNorm(256) | `Encoder` L143–155 |
| 二维位置编码 | 归一化坐标的正弦/余弦编码，加到 `[b,h,w,d]` 特征上 | `ImgPosEnc` [pos_enc.py L45–110](../../third_party/BTTR/bttr/model/pos_enc.py) |
| 展平 | `[b,h,w,d] → [b,h·w,d]`，mask 同步展平 | `Encoder.forward` L157–188 |

mask 在 conv stride 2、maxpool、两次 transition 时同步下采样（`x_mask[:, 0::2, 0::2]`），最终与特征图空间尺寸一致。

## 3. 解码器：Transformer

源码：[decoder.py](../../third_party/BTTR/bttr/model/decoder.py)

| 组件 | 实现与配置 | 源码位置 |
| --- | --- | --- |
| 词嵌入 | `Embedding(113, 256)` + LayerNorm | `Decoder` L46–71 |
| 词位置编码 | 正弦位置编码（上限 500） | `WordPosEnc` [pos_enc.py L9–42](../../third_party/BTTR/bttr/model/pos_enc.py) |
| Transformer | 3 层 `nn.TransformerDecoderLayer`，8 头，FFN 1024，dropout 0.3 | `_build_transformer_decoder` L16–43 |
| 因果 mask | 上三角 bool mask，禁止看未来词元 | `_build_attention_mask` L73–80 |
| 交叉注意力 | image 特征作为 memory；`memory_key_padding_mask=src_mask` 屏蔽 padding | `Decoder.forward` L82–122 |
| 输出层 | Linear(256, 113) | `self.proj` L71 |

参数总量实测 6,375,425（`run_meta.json` 与证据 JSON 一致）。

## 4. 双向训练

源码：[utils.py](../../third_party/BTTR/bttr/utils.py) 与 [bttr.py](../../third_party/BTTR/bttr/model/bttr.py)

1. `to_tgt_output(tokens, "l2r")`：`tgt = SOS + tokens`，`out = tokens + EOS`。
2. `to_tgt_output(tokens, "r2l")`：先把词元序列反转，`start_w=EOS`、`stop_w=SOS`；`tgt = EOS + reversed(tokens)`，`out = reversed(tokens) + SOS`。
3. `to_bi_tgt_out` 将两个方向拼接为 `[2b, l]`（L138–160）。
4. `BTTR.forward` 先编码一次图像，把 encoder 特征和 mask 在 batch 维复制为 `[2b, t, d]`，再与双向目标一起送入共享解码器（bttr.py L37–62）。
5. 损失为对 `2b` 条序列的交叉熵，`ignore_index=PAD_IDX`（utils.py L64–80）。

因此一个训练样本同时贡献前向和反向两个监督信号，编码器参数由两个方向共享。

## 5. 双向 beam search 与融合

源码：`Decoder._beam_search` L124–234、`_cross_rate_score` L236–275、`Decoder.beam_search` L277–300。

- 单张图像先编码一次；解码器分别执行 L2R 和 R2L beam search（`config.yaml` 默认 `beam_size=10`、`max_len=200`）。
- L2R 用 SOS 起始、EOS 停止；R2L 交换起止符。`Hypothesis` 会把 R2L 的序列反转回 L2R 顺序（utils.py L13–41）。
- 每个方向最多收集 `beam_size` 条完成假设。对完成假设用另一方向做 teacher-forced 交叉熵，取负作为附加分数（`_cross_rate_score`）。
- 两个方向共 `2 × beam_size` 条候选合并；最终取 `score / len(seq) ** alpha` 最大者（`LitBTTR.vision`/adapter 中 `alpha=1.0`）。
- beam search 在实现上只接受单张图像（`src.size(0) == 1` 断言，decoder.py L149–153），因此训练期验证和统一 runner 都逐样本解码。

## 6. 损失、优化器与学习率调度

| 项目 | 上游行为 | 本项目 |
| --- | --- | --- |
| 损失 | `F.cross_entropy`，双向拼接，忽略 PAD | 完全复用 `ce_loss` 与 `to_bi_tgt_out` |
| 优化器 | `Adadelta(lr=1.0, eps=1e-6, weight_decay=1e-4)` | 完全一致 |
| 调度器 | `ReduceLROnPlateau(mode="max", factor=0.1)`，监控 `val_ExpRate`，`patience=20 // check_val_every_n_epoch` | 同一类与超参数；监控改用内部 val `val_norm_em`；`patience` 按验证次数计 |
| 上游验证 | 以 `test_year`（默认 2014）作为验证集 | 只使用内部 `val`（884 条），三个官方 test 与 photo_test 未参与 |
| 上游选模 | `ModelCheckpoint(monitor="val_ExpRate", mode="max", save_top_k=1)` | `monitor="val_norm_em", mode="max", save_top_k=1, save_last=True` |

上游 `configure_optimizers` 见 [lit_bttr.py L157–179](../../third_party/BTTR/bttr/lit_bttr.py)。本项目子类见 [bttr_module.py](../../src/cogniverse/training/bttr_module.py) `configure_optimizers` L148–178。

**调度频率。** Lightning 在 `(epoch + 1) % frequency == 0` 时更新 epoch 级调度器。若每 2 个 epoch 验证一次，调度器 `frequency` 也必须是 2，否则在无验证的 epoch 上监控值不存在会报错。本项目将 `scheduler_frequency` 设为 `val_every_n_epochs`，并按“验证次数”解释 patience；`scheduler_patience=10` 在每 2 epoch 验证一次时等价于上游的 20 epoch / 10 次验证。

## 7. 单卡训练映射与 batch/梯度累积

上游示例为 4 卡 DDP、每卡 `batch_size=8`，有效 batch 约 32；`config.yaml` 的 `max_epochs=300`、`check_val_every_n_epoch=2`。本项目在单张 A100 80GB 上：

| 项目 | 本项目设置 | 说明 |
| --- | --- | --- |
| micro-batch | 最多 8 个样本 | 与上游每卡 batch 8 一致，BN 统计粒度一致 |
| 梯度累积 | 4 | 一个优化器步看到约 30.5 个样本（实测 batch plan 均值 7.631） |
| 有效 batch | 30.522 | 接近上游 4×8=32 |
| 批内像素预算 | 1,500,000 padded pixels | 约束 `len(batch) × maxH × maxW`，比只约束原始面积更严格 |
| 每 epoch micro-batch | 1,042 | 上游 4 卡时每卡约 276 个预分 batch |
| precision | FP32 | 先保证正确性；未启用 AMP |
| seed | 42 | 上游示例为 7；属于运行配置差异，不属于模型超参数 |

**与 DDP 的差异。** Lightning 的梯度累积对 micro-batch 梯度求和，而 4 卡 DDP 在进程间对梯度求平均。Adadelta 的更新对梯度整体缩放近似不敏感，但 `eps` 与 weight decay 使两者并非严格恒等。本文档不声称单卡累积与四卡 DDP 数值完全等价。BN 统计按 8 样本 micro-batch 计算，这一点与上游每卡 batch 8 一致。

**日志缩放。** Lightning 在梯度累积时把传给 `on_train_batch_end` 的 loss 按 `1/grad_accum` 缩放。Phase 2 首次正式 run 的资源监控打印和 `steps.jsonl` 因此是真实 loss 的 1/4；Lightning CSV 的 epoch `train_loss` 以及验证指标不受影响。训练本身不读取这些日志。Phase 2 完成后在监控内乘回 `grad_accum`；历史 run 的曲线以 ×4 校正展示，并在 Phase 2 记录中注明。

数据层每 epoch 保持固定的批成员（按面积排序打包），只对 batch 顺序做确定性洗牌。这与上游“先预分 batch，再 `DataLoader(shuffle=True)`”的语义一致，并保证 batch 数恒定。Lightning 的 `set_epoch` 会调用到本项目的 `BTTRBatchSampler.sampler.set_epoch`。

## 8. 数据层与冻结契约

源码：[bttr_data.py](../../src/cogniverse/training/bttr_data.py)、[bttr_batching.py](../../src/cogniverse/training/bttr_batching.py)

- `BTTRDataset` 按 manifest 读取 canonical PNG，校验格式与尺寸，反相为 BTTR 输入，并转成词表索引。
- `collate_bttr` 复用上游 `Batch` 语义：零填充、`True` 为 padding。
- `BTTRBatchSampler` 用 manifest 的 `height/width` 做面积感知打包，保证每个样本在每 epoch 恰好出现一次，并显式列出超过上游 320,000 像素的图片。
- 训练启动时一次性校验全部图像 SHA256（正式 run 校验 8,835 张，3.0 s），之后每个 epoch 直接读取，避免重复哈希。
- 数据指纹固定为 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`；训练入口会核对 manifest 与指纹，指纹不符直接失败。

**超像素阈值。** 上游 `data_iterator` 的 `MAX_SIZE=32e4` 会静默跳过超限图像。冻结数据中有两张：train `formulaire026-equation008`（1280×258，330,240 px）与 val `formulaire027-equation007`（2009×183，367,647 px）。本项目不丢弃它们：train 图在正式计划中作为单样本 batch 保留，val 图在验证/runner 中逐样本处理；证据见 `reports/phase2/bttr_oversize_coverage.json`，其中包括 CPU 前向与 beam 解码实测。

## 9. 验证、选模与 checkpoint

- 训练期验证逐样本运行上游 `BTTR.beam_search`，解码结果转成空格分隔的原始词元串，再用项目 `latex-v1` 规范化，与 `latex_target` 比较。
- `val_norm_em`：规范化后 exact match 的逐样本均值（0/1 平均），是选模与调度监控指标。
- `val_exp_rate`：与上游 `ExpRateRecorder` 同口径的词元序列 exact match，仅用于对照，不参与选模。
- `val_decode_capped`：选中假设长度达到 `max_len` 的比例，用于监控截断。
- **预注册的选模解码**：内部 val 使用 `beam_size=3`、`max_len=120`。内部 val 的 gold 最长 75 个上游 token，正确完成至多需要 76 步；120 留有充分余量。选定 checkpoint 后再用冻结推理配置 `beam_size=10`、`max_len=200` 重新评测。
- **checkpoint 语义**：`best-*.ckpt` 由 `val_norm_em` 最大选出；`last.ckpt` 是最近一次验证/epoch 结束时的恢复点；`final.ckpt` 是本次进程结束时的精确状态（包括 `max_steps` 中途停止）。严格续跑应优先 `--resume-from final.ckpt`，普通 epoch 级恢复使用 `--resume`（默认 `last.ckpt`）。
- 早停：`EarlyStopping(monitor="val_norm_em", mode="max", patience=15)`，按验证次数计。
- 所有训练、调度与选模只读取内部 train/val；三个官方 test 与 photo_test 未参与。

## 10. 与上游行为的差异汇总

| 差异 | 上游 | 本项目 | 原因 |
| --- | --- | --- | --- |
| Lightning CLI | `pytorch_lightning.utilities.cli.LightningCLI`（1.3.5） | 显式构造 `Trainer`（Lightning 2.5.5） | 旧 CLI 在 Lightning 2 导入失败；模型与损失不变 |
| 数据模块 | ZIP + `data_iterator`，`test_year` 作验证 | 冻结 manifest 数据层，内部 val | 防泄漏与统一契约 |
| 批处理 | 预分 batch，超 320k 像素跳过 | 面积感知打包，超限保留 | 显式覆盖，不丢样本 |
| 验证指标 | `val_ExpRate`（词元 exact） | `val_norm_em`（latex-v1 exact） | 项目统一口径；另记 `val_exp_rate` |
| 调度监控 | `val_ExpRate` | `val_norm_em` | 与选模指标一致 |
| 验证频率 | 每 2 epoch | 每 2 epoch | 与上游一致 |
| 选模 beam | 10 / 200 | 3 / 120；最终 checkpoint 用 10 / 200 复评 | 单卡验证成本；预注册 |
| seed | 7 | 42 | 项目统一 seed |
| precision | 未显式 | FP32 | 正确性优先 |
| 训练规模 | 4×A100，300 epoch 示例 | 单 A100，30 epoch 起步（可续跑） | 资源与课程周期 |

## 11. 复现入口

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse

# 首次训练（GPU 0；默认 30 epoch、4 小时自限）
scripts/train_bttr.sh

# 从 last.ckpt 续跑
scripts/train_bttr.sh --resume

# 从中途 final.ckpt 精确续跑
scripts/train_bttr.sh --resume --resume-from checkpoints/bttr/phase2-main-seed42/checkpoints/final.ckpt

# 统一 runner 推理与评分
PYTHONPATH=src:third_party/BTTR CUDA_VISIBLE_DEVICES=0 \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact <best.ckpt> --config configs/bttr.yaml --device cuda:0 \
  --split val --sample-id <id> --output results/runs/<run>/bttr --purpose smoke
CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/<run>/bttr --output results/runs/<run>/bttr/scored
```

实际运行状态、命令退出码、吞吐、显存与产物路径见 [Phase 2 记录](../progress/phase2.md)。

## 12. 参考

- Zhao et al., *BTTR: A Bidirectional Transformer Model for Handwritten Mathematical Expression Recognition*, ICDAR 2021, <https://arxiv.org/abs/2105.02412>。
- 上游代码：<https://github.com/Green-Wood/BTTR/tree/43cabd43a3447ed62900182826325bd8810b9238>。
- 数据契约：[docs/data_contract.md](../data_contract.md)。
- 兼容 ADR：[docs/decisions/002-bttr-compatibility.md](../decisions/002-bttr-compatibility.md)、[004-bttr-phase2-training.md](../decisions/004-bttr-phase2-training.md)。
