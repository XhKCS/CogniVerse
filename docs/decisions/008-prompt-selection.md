# ADR 008：零样本 prompt 是否替换为 P6

日期 2026-12-02。状态：**已被 [ADR 009](009-zero-shot-p6.md) 取代**。
关联 [ADR 003](003-vlm-processor-and-lora.md)、
[ADR 007](007-phase4-lora-bundle-integration.md)。

> 2026-12-03 更新：用户明确要求把零样本 prompt 也切换为 P6。本 ADR 的“不替换”
> 结论保留为历史记录；当前配置见 ADR 009。

## 背景

同伴的 LoRA adapter 使用 P6 prompt：在本仓库四行 `vlm-zero-prompt-v1` 前增加
一句角色指令：

```text
You are an expert in handwritten mathematical formula recognition, outputting only standard LaTeX.
```

同伴报告称 P6 在其 dev200 prompt 实验中胜出，但交付包没有包含
`outputs/prompt_study/results.json` 或完整对比表，只保留了结论。因此无法复核
P6 相对四行 prompt 的具体增益。需要决定是否把本仓库 Phase 3 的冻结 prompt 也
换成 P6。

## 证据

1. **本仓库 Phase 3 已冻结四行 prompt**：内部 val 884/884，Norm-EM 53.28%，
   render 99.89%，p50 491 ms。替换 prompt 会使这份冻结结果失效，必须重跑
   Phase 3 才能继续使用同一组数字。
2. **同伴 P6 的官方 test 结果不可直接比较**：Norm-EM 51.2% 对应 2014/2016/2019
   官方 test 及其自己的数据划分；本仓库官方 test 仍为 `NOT_RUN`。
3. **补充 A/B smoke**：在 `cv_bundle/dev_prompt` 上抽 16 条按长度分层的样本，
   用同一 base revision、同一预处理、greedy、`max_new_tokens=96`，只改变 prompt：

   | 指标 | P4（本仓库） | P6 |
   | --- | ---: | ---: |
   | normalized exact | 9/16 | 9/16 |
   | 仅 P4 正确 | 0 | — |
   | 仅 P6 正确 | — | 0 |
   | 两者都对 | 9 | 9 |
   | 两者都错 | 7 | 7 |

   13/16 条原始输出完全相同；P6 在 2 条上少了 `$...$` 包裹（`latex-v1`
   规范化本来就会去包裹，指标不变），另 1 条长样本把 `P` 写成 `p`，两者都错；
   规范化后 15/16 相同，exact 9/9，没有“P6 对、P4 错”的样本。该 smoke 是 CPU
   上的小样本开发集实验，不是官方 benchmark；但它没有显示出 P6 的优势。

   证据：[`reports/phase4/prompt_ab/result.json`](../../reports/phase4/prompt_ab/result.json)、
   [`run.log`](../../reports/phase4/prompt_ab/run.log)。

## 决策

**不替换本仓库零样本 prompt。** 继续使用 `configs/vlm_zero.yaml` 的四行
`vlm-zero-prompt-v1`；P6 只用于 `configs/vlm_lora.yaml` 中同伴 adapter 的
artifact-native 推理。

理由：

- 没有可复核的 P6 优势证据；16 条配对 smoke 打平。
- 替换会破坏 Phase 3 的冻结契约，必须重跑 val884 及所有依赖该 prompt 的记录。
- P6 的唯一新增是角色句；它可能改善格式遵循，但本仓库已有规范化/清洗，
  对最终指标没有可见增益。
- 保持零样本与 Phase 3 文档、测试和报告一致，比追随一个未附原始结果的
  prompt 结论更稳妥。

## 后果

- 当时 Web 中零样本（P4）与 LoRA（P6）prompt 不同；2026-12-03 已按用户要求
  统一为 P6，见 ADR 009。
- 若后续拿到同伴的完整 dev200 结果，或在本仓库 val884 上做完整配对实验并
  显示 P6 显著更好，可以新建 ADR 重新评估；届时应同时重跑 Phase 3，而不是
  只改配置。
- 同伴报告的 61.6% 仍只作为外部证据，不进入本仓库结果表。

## 备选方案

- **直接换成 P6**：本 ADR 当时不采用；2026-12-03 用户明确要求后已采用，见
  ADR 009。切换后 Phase 3 的 53.28% 仍是 P4 历史值，未重跑。
- **两套 prompt 都保留**：曾是 P4 零样本、P6 LoRA；现已统一为 P6。
- **用 P6 重跑 Phase 3 后再比较**：仍需要 GPU 预算和重跑全部 val884；未执行。
