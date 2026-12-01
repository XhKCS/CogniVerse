# ADR 004｜BTTR Phase 2 单卡训练、验证与选模协议

日期 2026-11-30 · 状态 已采用（Phase 2）

## 背景

Phase 0/1 已验证原版 BTTR 网络、双向损失、checkpoint 保存重载和 beam 解码可在 Lightning 2 + PyTorch 2.8 下运行，统一 runner 也已在 A100 上推理。Phase 2 需要：

- 从随机初始化在冻结内部 train 上重训基线，而不是只加载 Phase 0 一步 checkpoint；
- 只使用内部 train/val 做训练、调度、早停与 checkpoint 选择；
- 在单张 A100 上保持上游优化器、损失与双向搜索；
- 对超过上游 320,000 像素阈值的两张图显式处理；
- 产出可恢复的训练入口和可被现有 adapter 加载的 checkpoint。

## 决策

1. **复用上游模型与训练逻辑，不重写网络。** `src/cogniverse/training/bttr_module.py` 的 `CogniVerseBTTR` 继承 `LitBTTR`，保留 DenseNet 编码器、Transformer 解码器、`to_bi_tgt_out`、`ce_loss`、Adadelta 和双向 `beam_search`。只覆盖 `training_step`（加日志）、`validation_step`（内部 val Norm-EM）和 `configure_optimizers`（监控指标与 frequency）。`__init__` 签名与 `LitBTTR` 完全一致，checkpoint 的 `hyper_parameters` 因此仍可由 `LitBTTR.load_from_checkpoint` 加载，现有 adapter 不用改。

2. **manifest 数据层替代旧 datamodule。** 新数据层从 `data/manifests/{train,val}.jsonl` 读取，使用 `latex_raw.split()` 映射上游词表。canonical PNG 先反相为黑底亮字，与上游 BMP 逐像素一致；零填充和 bool mask（`True` = padding）沿用上游语义。旧 `data_iterator` 的 320,000 像素跳过逻辑不再使用。

3. **面积感知打包 + 超限保留。** 每个 epoch 固定批成员（按面积排序），batch 上限 8，padded 像素预算 1,500,000（`len(batch) × maxH × maxW`）；每 epoch 只确定性洗牌 batch 顺序。每个样本恰好出现一次。超过上游 320,000 像素的 train/val 图分别作为单样本 batch 保留，并写入运行元数据与覆盖证据；不丢弃、不改变评测分母。

4. **单卡 batch 与梯度累积。** micro-batch 8、梯度累积 4，有效样本约 30.5，接近上游 4 卡 ×8=32。BN 统计与上游每卡 batch 8 一致。Adadelta 的更新近似对梯度缩放不敏感，但本项目不声称累积与 DDP 求平均数值恒等。精度先固定 FP32。

5. **内部 val Norm-EM 作为唯一选模指标。** 验证逐样本解码，用 `latex-v1` 规范化后与 `latex_target` 做 exact match，`val_norm_em` 取逐样本均值。另记 `val_exp_rate`（上游词元 exact）和 `val_decode_capped` 作为对照/诊断。调度器与 `ModelCheckpoint` 都监控 `val_norm_em`，避免“选模指标与调度指标不一致”。

6. **预注册的选模解码与最终解码分离。** 内部 val 每 2 epoch 评估一次，选模解码为 `beam_size=3, max_len=120`。内部 val gold 最长 75 个 token，正确完成至多 76 步，120 有余量。选定 checkpoint 后再用冻结推理配置 `beam_size=10, max_len=200` 复评。该分离在执行正式训练前写入配置，不根据测试结果调整。

7. **验证频率与调度频率对齐。** Lightning 在 `(epoch + 1) % frequency == 0` 时更新 epoch 调度器。`scheduler_frequency=val_every_n_epochs`，`scheduler_patience` 按验证次数解释；每 2 epoch 验证时 `patience=10` 等价于上游 20 epoch。早停 `patience=15` 次验证。

8. **checkpoint 语义。** `best-*.ckpt` 按 `val_norm_em` 最大保存；`last.ckpt` 是最近验证/epoch 结束恢复点；`final.ckpt` 是本次进程结束时的精确状态（含 `max_steps` 中途停止）。严格续跑优先 `--resume-from final.ckpt`，普通 epoch 级恢复用 `--resume`（默认 last）。

9. **正式训练预算。** 在 GPU 0 上以 30 epoch、4 小时自限启动；`Timer(interval="epoch")` 到点后停在 epoch 边界。若 30 epoch 后 val Norm-EM 仍在改善，可用 `--resume` 延长；任何延长都记录在 Phase 2 记录中。三个官方 test 与 photo_test 不参与本阶段。

## 影响与风险

- **选模解码与最终解码不同**可能使 best checkpoint 在 10/200 下略优于或劣于选择时的 3/120 排名；最终报告以 10/200 的全 val 复评为准，并单独注明。
- **单卡 vs 四卡**：有效 batch 接近，但优化轨迹不会与论文完全一致；不据此宣称复现论文数值。
- **训练时长**：30 epoch 是课程预算下的起步规模，不是上游 300 epoch 的等价复现；结果需如实标注训练状态。
- **验证成本**：随机初始化早期 beam 解码接近 `max_len`，全 val 较慢；每 2 epoch 和 3/120 是显式的成本/覆盖折中。
- **超限图**：train 超限图作为单样本 batch 会带来一次较小的 BN 统计；这与上游“预分 batch 可能出现单样本尾批”的行为同类，已记录覆盖。
- **词表来源**：继续使用上游 110 词固定词表；内部 train/val OOV 为 0。未用官方测试标签扩表。

## 相关

- [Phase 2 原始任务](../specs/prompts/Phase2_BTTR基线复现.md)
- [BTTR 兼容 ADR 002](002-bttr-compatibility.md)
- [BTTR 方法文档](../report/bttr_method.md)
- [Phase 2 记录](../progress/phase2.md)
