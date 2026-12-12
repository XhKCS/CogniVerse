# ADR 009：按用户要求将零样本 prompt 切换为 P6

日期 2026-12-03。状态：已采用。取代 [ADR 008](008-prompt-selection.md) 中“零样本
保留 P4”的结论。

## 背景

ADR 008 基于 16 条配对 smoke（P4 9/16、P6 9/16、无 P6-only 正确）决定不替换
Phase 3 的四行 P4 prompt。2026-12-03 用户明确要求：把零样本 VLM 的提示词也换成
第三个模型使用的 `cv_bundle/prompts/chosen_prompt.txt`（P6）。用户的要求优先于
此前“证据不足则不换”的保守决策。

## 决策

- `configs/vlm_zero.yaml` 的 prompt 从四行 P4 改为 P6，逐字使用
  `cv_bundle/prompts/chosen_prompt.txt`。
- `configs/vlm_shared.yaml` 同步为 P6，`prompt_version` 改为
  `vlm-zero-prompt-v2-p6`，保持共享配置测试通过。
- `configs/vlm_lora.yaml` 已经是 P6，因此零样本、LoRA、Web 中两个 Qwen 模型的
  文本 prompt 现在一致。
- 测试 `tests/unit/test_vlm_config.py` 增加“零样本 prompt 以角色句开头”和
  “零样本与 LoRA prompt 完全相同”的断言。

## 影响与限制

1. **Phase 3 历史结果不重算。** 现有 val884 Norm-EM 53.28%、render 99.89%、
   p50 491 ms 以及 16 条错误分析都是在 P4 下得到的。本文件记录的是历史事实，
   不能把当前配置当作这些数字的复现配置。要得到 P6 的正式零样本指标，必须按
   Phase 3 协议重跑 val884（尚未执行）。
2. 16 条配对 smoke 仍保留在 `reports/phase4/prompt_ab/`，其结论是“没有观察到
   P6 优势”；这次切换是用户的产品/一致性选择，不是基于该 smoke 的统计结论。
3. 2026-12-07 已把零样本 `image_min_pixels` 也改为 `65536`，与 LoRA 配置一致；
   现在两个 Qwen 模型的 prompt 和图像预算相同，剩余差异主要是 adapter 权重。
   仍不能把 LoRA 的差异全部归因于权重（训练数据/划分不同）。
4. P6 的官方 test 报告仍是同伴的外部结果，不属于本仓库 Phase 3/4 结果。

## 验证

- 配置测试：14 passed；零样本与 LoRA prompt 完全相同，且与
  `cv_bundle/prompts/chosen_prompt.txt` 逐字一致；共享配置逐键一致。
- 已重启 8012 的零样本 worker，`/health` 返回 `ready`；三模型 E2E 仍为
  `completed`。该样本零样本原始输出仍带 `$$` 包裹（后端规范化会去掉），
  说明 P6 不是格式保证。证据 `reports/phase4/e2e-p6-zero.json`。
- 未重跑 val884，因此在报告中必须同时标注“当前配置 P6”和“历史指标 P4”。

## 2026-12-07 追加：P6 + 65536 重跑

- `results/runs/phase5-vlm-zero-p6-val884/`：884/884，Norm-EM **54.52%**（v2 层 A；v1 为 52.83%）、
  Raw EM 6.56%、SER 9.70%、NED 9.66%、render 99.77%、failure 0.23%、
  p50 534.3 ms / p95 1683.0 ms。
- 与 P4 + 1024 的 v2 55.43%（v1 53.28%）不是单变量对照（prompt 和图像预算同时变化）；
  ADR 008 的 smoke 也没有证明 P6 更优。结论保持“用户要求的一致性切换”，
  不宣称 P6 带来统计提升。
- 评分证据：`reports/phase5/vlm-zero-p6-score.log`；run：
  `results/runs/phase5-vlm-zero-p6-val884/scored/metrics.json`。

## 备选方案

- 保持 P4：被用户明确要求覆盖，不采用。
- 两套 prompt 并存：会造成 Web 两个 Qwen 模型不一致，不采用。
- 立即重跑 val884：需要 GPU 预算并会改变 Phase 3 记录；本次只做配置切换，
  重跑留待后续明确授权。
