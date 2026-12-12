# Phase 3｜Qwen3-VL 零样本推理

日期 2026-12-01（Asia/Shanghai）。范围为 Qwen3-VL-4B-Instruct 零样本 adapter、冻结配置、内部 val 真实推理、错误分析和接口一致性检查。**不训练模型、不运行官方 test、不运行 `photo_test`**。

> **2026-12-03 配置变更**：按用户要求，`configs/vlm_zero.yaml` 与
> `configs/vlm_shared.yaml` 的 prompt 已从四行 P4 切换为 P6，与同伴 LoRA
> adapter 相同。本文件记录的 val884 Norm-EM 53.28%、配置 hash 和错误分析
> 都是 **P4 历史结果**（`image_min_pixels=1024`）。
>
> **2026-12-07 P6 重跑**：`image_min_pixels` 对齐为 65536 后重跑
> `results/runs/phase5-vlm-zero-p6-val884`：884/884。
> **2026-12-10 层 A 重评分（latex-v2-strict）**：P6 Norm-EM **54.52%**、
> Raw EM 6.56%、SER 9.45%、NED 9.47%、render 99.77%、failure 0.23%
> （1 TRUNCATED / 1 INVALID_FORMAT），p50 534.3 ms / p95 1683.0 ms。
> P4 的 v2 重评分为 **55.43%**；v1 评分保留在 `scored-v1/`。
> 由于 prompt 和图像预算同时变化，不能把它当作 P4 的单变量对照。
> 决策见 [ADR 009](../decisions/009-zero-shot-p6.md)。

## 目标与边界

- 复用 Phase 0/1 的本地 snapshot、processor、官方 chat template 和 `cogniverse.evaluation.runner`。
- 冻结英文转写 prompt、`do_sample=false`、`max_new_tokens=256`、图像像素预算和 BF16/SDPA。
- 在内部 val 上做完整批量推理与评分；保留逐样本原始输出、时延、显存和失败码。
- 不加入 few-shot、OCR、规则纠错或二次 LLM；不根据 test 调 prompt/图像预算。
- 为 Phase 4 留下同一 base revision、processor、prompt、生成和图像设置的共享配置。

## 完成内容

| 项目 | 状态 | 证据 |
| --- | --- | --- |
| 本地 base 模型/revision 校验 | PASS | snapshot 目录名必须等于 revision；权重/index 完整 |
| processor / chat template 加载 | PASS | 复用 `Qwen3VLForConditionalGeneration` + `AutoProcessor`；`processor_default` |
| BF16 + SDPA 推理 | PASS | `run_meta` 记录 dtype/attention |
| 固定 prompt / 生成配置 | PASS | `configs/vlm_zero.yaml`；prompt 与 shared 配置一致 |
| 内部 val 批量推理 | PASS | 884/884，退出码 0，无缺失 |
| 统一评分 | PASS | `latex-v2-strict`（层 A），Node 22.22.1 + KaTeX 0.19.1；v1 备份 `scored-v1/` |
| 原始输出/截断/失败记录 | PASS | 884 条 `predictions.jsonl`；0 截断；1 条 `INVALID_FORMAT` |
| prompt echo 检查 | PASS | 0 条输出复述 prompt |
| 10–20 条真实错误分析 | PASS | 16 条，`reports/phase3/vlm_zero_error_analysis.json` |
| 配置冻结 hash | PASS | `vlm_zero.yaml` `3fdbce…`；`vlm_shared.yaml` `7f4851…` |
| 模型误把输入提示词当结果 | PASS | prompt echo 0；无解释性文字 |
| 与 Phase 2 接口一致 | PASS | 复用 `FormulaRecognizer`、`RecognitionResult`、runner、manifest |
| 官方 test2014/2016/2019 | **NOT_RUN** | 按阶段边界 |
| `photo_test` | **NOT_RUN** | 未采集 |
| 官方结构 ExpRate | **NOT_RUN** | 只报告项目 Norm-EM |

## 实际运行与结果

| 命令 | 退出码 | 结果 |
| --- | ---: | --- |
| `runner run --model qwen3vl_zero --split val --purpose frozen_eval` | 0 | 884/884 预测；初始加载 5.77 s；`reports/phase3/vlm-zero-val884.log` |
| `runner score --run results/runs/phase3-vlm-zero-val884` | 0 | v2 Norm-EM 55.43%；`.../scored/metrics.json` |
| `scripts/analyze_vlm_errors.py` | 0 | 413 条失败，16 条样例；`reports/phase3/vlm_zero_error_analysis.json` |
| `scripts/plot_vlm_examples.py` | 0 | `reports/phase3/vlm_zero_examples.png` |
| `CV_NODE=…/node v22.22.1 pytest`（项目测试） | 0 | 当时 `43 passed, 2 skipped`；web 测试在 cv-eval 无 FastAPI 时跳过 |

关键指标：

| 项目 | 值 |
| --- | ---: |
| 内部 val 样本 | 884 |
| Norm-EM | 55.43%（v2 层 A） |
| Raw EM | 5.32% |
| SER / NED | 7.69% / 9.22% |
| Render rate | 99.89% |
| Failure rate | 0.11%（1 条 `INVALID_FORMAT`） |
| Strict output | 46.49% |
| p50 / p95 时延 | 491.1 / 1658.2 ms |
| 峰值 allocated / reserved | 8,557 / 8,626 MiB |
| 生成 token max | 99（`max_new_tokens=256`，无截断） |
| 原始输出带 `$` 包裹 | 470（53.2%） |
| prompt echo | 0 |
| 词法失败 / 格式等价诊断 | 413 / 57 |
| 宽容诊断 Norm-EM（仅分析） | 59.73% |

完整结果、样例和限制见 [VLM 零样本结果](../report/vlm_zero_results.md)。

## 配置冻结

`configs/vlm_zero.yaml` 包含：

- `model_id` / `model_revision` / `dtype=bfloat16` / `attention=sdpa`；
- 固定 prompt 与 `prompt_version=vlm-zero-prompt-v1`；
- `processor_chat_template=processor_default`，`image_regularizer=llamafactory.qwen3_vl`；
- `image_min_pixels=1024`，`image_max_pixels=262144`；
- `do_sample=false`，`use_model_defaults=false`，`max_new_tokens=256`，`seed=42`。

`configs/vlm_shared.yaml` 是 Phase 4 的共享契约；`tests/unit/test_vlm_config.py` 断言零样本配置逐键一致，防止 LoRA 阶段悄悄修改 base/prompt/processor/生成设置。

## 产物

| 产物 | 路径 |
| --- | --- |
| 预测 | `results/runs/phase3-vlm-zero-val884/predictions.jsonl` |
| 运行元数据 | `results/runs/phase3-vlm-zero-val884/run_meta.json` |
| 评分 | `results/runs/phase3-vlm-zero-val884/scored/{metrics.json,sample_metrics.jsonl}` |
| 错误分析 | `reports/phase3/vlm_zero_error_analysis.json` |
| 样例拼图 | `reports/phase3/vlm_zero_examples.png` |
| 日志 | `reports/phase3/vlm-zero-val884{,-score}.log` |

## 风险与未完成

- 只报告内部 val；不是 CROHME 官方测试精度，也不是官方结构 ExpRate。
- 词法 `latex-v1` 对 `\left/\right`、`\rightarrow/\to` 敏感；57 条格式等价失败已单独诊断，但不改冻结指标。
- 零样本对细粒度符号、上下标归属和关系符仍有明显错误；这为 Phase 4 LoRA 的配对比较提供了基线。
- 未做 prompt 搜索、few-shot、OCR 或二次修复；这些被实验方案禁止。
- 未运行 `photo_test`；真实照片评测留待采集与双人复核后。

## 下一阶段入口（Phase 4）

- 使用同一 `.cache/models/.../ebb281ec...` snapshot、`configs/vlm_shared.yaml` 中的 prompt/processor/图像/生成设置。
- LoRA 训练只使用内部 train/train25；不得用 val 选 prompt 或超参以外的测试信息。
- 训练后 adapter 必须用同一 `configs/vlm_zero.yaml` 推理入口做配对 val 推理；报告 adapter SHA、base revision 和生成配置。
- 本阶段没有修改 `third_party/BTTR`、BTTR checkpoint 或 Phase 2 结果。
