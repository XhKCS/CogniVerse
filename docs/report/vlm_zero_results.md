# Qwen3-VL-4B-Instruct 零样本结果（Phase 3，内部 val）

这是 Phase 3 的真实零样本结果，不是 mock，也不是 LoRA 结果。模型只使用冻结的内部 val 884 条做批量推理；CROHME 2014/2016/2019 与 `photo_test` 未参与本阶段。指标口径为项目 `latex-v2-strict`（层 A）Norm-EM，**不是**官方结构 ExpRate。

> **2026-12-03 配置变更**：按用户要求，`configs/vlm_zero.yaml` 已从四行 P4
> 切换为 P6（与 LoRA 相同），配置和 prompt SHA 均已变化。本报告中的指标、
> 配置 SHA、prompt SHA 和错误分析都是 **P4 历史结果**，未用 P6 重跑；不要把
> 当前配置当作本报告的复现配置。见 [ADR 009](../decisions/009-zero-shot-p6.md)。
>
> **2026-12-07 当前配置重跑**：P6 + `image_min_pixels=65536` 的
> `results/runs/phase5-vlm-zero-p6-val884/` 在 **2026-12-10 层 A 重评分**
> 后为 Norm-EM **54.52%**、Raw EM 6.56%、render 99.77%、p50 534.3 ms。
> 本报告 P4+1024 的 v2 重评分为 **55.43%**；v1 评分保留在 `scored-v1/`。
> 本报告余下章节的详细错误分析仍描述 P4 历史运行。

## 1. 冻结状态

| 项目 | 值 |
| --- | --- |
| 模型 | `Qwen/Qwen3-VL-4B-Instruct` |
| revision | `ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| 本地 snapshot | `.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| 配置 | `configs/vlm_zero.yaml`，SHA256 `3fdbce4b917c719ae077d0e38ca1c03217c5ce4859216501e7ce70a2b4d893df` |
| 共享配置 | `configs/vlm_shared.yaml`，SHA256 `7f48519c14dde54acfab5f956ed616f9b00f1f9120e71c0965bb3297cf698103` |
| prompt SHA256 | `1c4fa62540787fe4d61aec97c590b95d6b07882ea4826b4be783a75910801f43` |
| prompt | 固定英文转写指令：不求解、不化简、不改正、不解释；只返回 LaTeX |
| 解码 | `do_sample=false`，`max_new_tokens=256`，`use_model_defaults=False`，BF16，SDPA |
| 图像 | LlamaFactory `qwen3_vl` regularizer，min 1,024 px，max 262,144 px，保持长宽比 |
| chat template | processor 自带模板；不注入 few-shot |
| 运行范围 | 内部 val 884/884，`purpose=frozen_eval` |
| 运行目录 | `results/runs/phase3-vlm-zero-val884/` |
| 评分目录 | `results/runs/phase3-vlm-zero-val884/scored/` |
| 运行退出码 | 0（推理与评分均 0） |

配置在 val 批量运行前冻结；没有根据 test 调整 prompt、图像预算或生成参数。

## 2. 内部 val 指标（884 条）

| 指标 | 值 |
| --- | ---: |
| 覆盖 | 884/884，缺失 0 |
| Norm-EM | **55.43%**（v2 层 A） |
| Raw EM | 5.32%（原始字符串完全一致） |
| SER | 7.69% |
| NED | 9.22% |
| Render rate | 99.89%（883/884） |
| Failure rate | 0.11%（1 条 `INVALID_FORMAT`） |
| Strict output | 46.49% |
| 时延 p50 / p95 | 491.1 / 1658.2 ms |
| 平均时延 | 637.0 ms |
| 记录时延总和 | 约 563 s（884 条，不含模型加载） |
| 初始加载 | 5.77 s |
| 峰值显存 allocated / reserved | 8,557.4 / 8,626.0 MiB |
| 生成 token 数 min / median / max | 2 / 13 / 99 |
| 截断 | 0（`finish_reason` 全为 `stop`，最大 99 < 256） |

说明：

- Raw EM 很低不是因为公式都错，而是因为 470/884（53.2%）的原始输出带 `$...$` 或 `$$...$$` 包裹、且空格与标签源不同。`latex-v1` 会去掉这些包裹，Norm-EM 是主指标。Strict output（46.49%）表示原始输出与规范化结果完全一致的样本比例。
- 没有一条输出把 prompt 复述回来（prompt echo = 0），也没有解释性文字或截断。
- 唯一的 `INVALID_FORMAT` 是 `MfrDB2716` 输出 `.\frac{8}{2}`，以多余句点开头。

## 3. 格式差异诊断（不是官方指标）

`latex-v1` 是词法 token 比较，`\left(...\right)` 与 `(...)`、`\rightarrow` 与 `\to`、`\le` 与 `\leq` 都会被算作不同 token。为了解释误差，我们另做了一个**仅用于分析**的宽容比较：忽略 `\left/\right`、`\to` 别名、`\le/\ge`、`\dfrac` 和显式间距命令，但仍保留花括号与 token 顺序。

- 词法失败 413 条中，有 **57 条**在该诊断下等价（`format_only`）。
- 宽容诊断 Norm-EM 为 **59.73%**，仅用于说明格式差异，不替代当前 v2 的 55.43% 主指标，也不回写实验分数。

## 4. 真实正确样例

以下为 `raw_output` 经 `latex-v1` 后的预测，未做人工修补。

| sample_id | 结构 | 预测 | 时延 ms |
| --- | --- | --- | ---: |
| `105_edwin` | 长分式/高次项 | `\frac{b^{2}c^{2}-4b^{3}d-4ac^{3}+18abcd-27a^{2}d^{2}}{a^{4}}` | 1600.1 |
| `106_edwin` | 高次方程 | `y^{4}+y+1=0` | 407.4 |
| `109_edwin` | 根式/分式 | `\sqrt[x]{\frac{a}{b}}=\frac{\sqrt[x]{a}}{\sqrt[x]{b}}` | 1423.4 |
| `10_em_89` | 集合关系 | `T\in E` | 194.1 |
| `110_leissi` | 嵌套分式 | `\frac{1}{\frac{1}{2}(\frac{1}{a}+\frac{1}{b})}=\frac{2ab}{a+b}` | 1944.5 |
| `111_edwin` | n 次根/三角 | `\sqrt[n]{1}=\cos\frac{2k\pi}{n}+i\sin\frac{2k\pi}{n}` | 1193.2 |
| `116_edwin` | 二次公式 | `x=\frac{-b\pm\sqrt{b^{2}-4ac}}{2a}` | 1210.2 |
| `118_edwin` | 求和/上下标 | `P(x)=\sum_{i=0}^{n}a_{j}x^{j}` | 832.1 |

## 5. 真实错误与格式差异样例

拼图：[`vlm_zero_examples.png`](../../reports/phase3/vlm_zero_examples.png)。完整 16 条见 `reports/phase3/vlm_zero_error_analysis.json`。

| sample_id | 类别 | gold | 预测 | 观察 |
| --- | --- | --- | --- | --- |
| `2009210-947-146` | 单字符 | `g` | `9` | 字形相似 |
| `200923-131-317` | 结构 | `i` | `\frac{1}{1}` | 单字符被幻觉为分式 |
| `MfrDB2716` | 输出格式 | `\frac{8}{2}` | `.\frac{8}{2}` | 多余句点导致 `INVALID_FORMAT` |
| `MfrDB3388` | 关系符 | `h(x,y)=x^{y+\frac{1}{y}}` | `h(x,y)\leq x^{0+\frac{1}{2}}` | `=` → `\leq`，指数内容错误 |
| `MfrDB3251` | 结构 | `\sum ... (\frac{\sum a_i}{n})^p ...` | `...(\frac{\frac{\pi}{2}a_i}{h})^p...` | 求和被替换为乘积/分式 |
| `105_leissi` | 符号替换 | `-4ac^{3}` | `-4a^{3}c^{2}` | 指数归属错误 |
| `MfrDB1517` | 变量替换 | `\frac{1}{n}\sum_{k=1}^{n}a_k` | `\frac{1}{m}\sum_{k=1}^{m}a_k` | `n` → `m` |
| `2_em_3` | 格式等价 | `\{T\}` | `\left\{T\right\}` | 仅 `\left/\right` 差异，计入词法失败 |
| `126_leissi` | 格式等价 | `|x-\frac{p_n}{q_n}|\leq...` | `\left|x-\frac{p_n}{q_n}\right|\leq...` | 仅括号命令差异 |
| `93_edwin` | 格式等价 | `r(r_0\sin...)=...` | `r\left(r_0\sin...\right)=...` | 仅括号命令差异 |

误差分类（884 条）：

| 类别 | 数量 | 说明 |
| --- | ---: | --- |
| correct | 471 | 词法 Norm-EM 正确 |
| symbol_or_order | 348 | 符号替换、指数/顺序等真实差异 |
| format_only | 57 | 仅括号/别名差异（诊断） |
| relation_symbol | 4 | 关系符或关系两侧内容错误 |
| structure | 3 | 分式/根式/求和结构错误 |
| invalid_output | 1 | 输出格式非法 |

## 6. 结论与限制

- 零样本 Qwen 在内部 val 上 v2 词法 Norm-EM 55.43%（v1 历史 53.28%），明显低于 BTTR 正式基线的 70.02%；但零样本没有使用任何 CROHME 训练标签、few-shot 或二次修复。
- 主要错误是细粒度符号替换、上下标归属和关系符，而不是整体结构崩溃；格式差异（`\left/\right`、`\to`）会压低词法指标，报告中单独标注。
- 本结果只覆盖内部 val，不是 CROHME 官方 test，也不能与论文中不同 prompt/预处理的结果直接比较。
- 未运行官方结构 ExpRate；SymLG 全量评测仍待后续。
- 本报告的 P4 prompt、图像预算和生成配置是历史冻结配置；2026-12-03 当前配置
  已改为 P6，未重跑本报告的 val884。要与当前 LoRA 做配对比较，必须用 P6 按
  同一协议重跑零样本。

## 7. 复现命令

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
export CUDA_VISIBLE_DEVICES=0 HF_HOME="$PWD/.cache/huggingface" HF_HUB_OFFLINE=1
export PYTHONPATH=src OMP_NUM_THREADS=2

envs/cv-vlm/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model qwen3vl_zero \
  --artifact .cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17 \
  --config configs/vlm_zero.yaml --device cuda:0 --split val \
  --output results/runs/phase3-vlm-zero-val884 --purpose frozen_eval \
  --timeout 180 --warmup 1

CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/phase3-vlm-zero-val884 \
  --output results/runs/phase3-vlm-zero-val884/scored

PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_vlm_errors.py \
  --run results/runs/phase3-vlm-zero-val884 --data-root data \
  --output reports/phase3/vlm_zero_error_analysis.json \
  --examples reports/phase3/vlm_zero_examples.json --max-examples 16
```

## 8. 产物

| 产物 | 路径 |
| --- | --- |
| 逐样本预测 | `results/runs/phase3-vlm-zero-val884/predictions.jsonl` |
| 运行元数据 | `.../run_meta.json` |
| 评分 | `.../scored/metrics.json`、`.../scored/sample_metrics.jsonl` |
| 错误分析 | `reports/phase3/vlm_zero_error_analysis.json`、`reports/phase3/vlm_zero_error_summary.log` |
| 样例拼图 | `reports/phase3/vlm_zero_examples.png` |
| 推理日志 | `reports/phase3/vlm-zero-val884.log` |
| 评分日志 | `reports/phase3/vlm-zero-val884-score.log` |
