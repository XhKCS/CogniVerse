# E1 官方 test 失败分析（Phase 5）

日期 2026-12-08。范围：M1 BTTR、M2 Qwen 零样本、M3 同伴 LoRA adapter 在
test2014/2016/2019 的 9 个冻结 run。**这是描述性错误归因，不是用官方 test 调参。**
所有原始预测、逐样本评分和失败案例保留在：

- `results/runs/phase5-e1-*/`
- `results/summary/error_analysis.json`
- `reports/phase5/error_cases.csv`（5,230 条错误记录）

## 1. 总体结果与“重灾区”概览

| 模型 | 历史 v1（backup） | **当前官方 v2（层 A）** | 广义结构诊断 B | 失败数（v2） |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 28.57% | **28.57%** | 29.05% | 2,380 |
| M2 Qwen 零样本 | 51.29% | **52.31%** | **58.16%** | 1,589 |
| M3 Qwen LoRA | 62.15% | **62.15%** | **63.27%** | 1,261 |

层次定义见 [LaTeX 等价性审计](latex-equivalence.md)：

- **层 A（严格命令别名）**：`\le`/`\leq`、`\ge`/`\geq`、`\ne`/`\neq`、
  `\to`/`\rightarrow`、`\lt`/`<`、`\gt`/`>`。这里 `\le` 就是 ≤，不是严格小于；
  `\lt` 才是 <。
- **层 B（广义结构诊断，非严格等价）**：层 A + 去掉 `\left/\right` + 只折叠
  单 token 花括号（`q_{t}`/`q_t`、`x^{2}`/`x^2`）。**不合并 `\ldots`/`\cdots`**。

**关键发现：层 A 已正式实施并重跑全部评分；v1 下 M2 有 34 个失败仅由层 A
解释，已被 v2 修正。层 B 在 v2 基础上还能额外解释 M2 195 个、M3 37 个、M1 16 个
失败。** v1 备份在 `scored-v1/`；层 B 是布局/分组诊断，不改变正式主表，也不能
把 `\ldots`/`\cdots` 当作严格等价。

## 2. 结构维度：哪里最差

下表为 **v2 → 层 B 广义结构诊断值**；同一公式可有多标签，所以各标签 n 之和大于 3,332。

| 结构 | M2 零样本 | M3 LoRA | M1 BTTR |
| --- | ---: | ---: | ---: |
| integral_sum | 30.08% → **35.77%** | 46.61% → **47.15%** | 15.72% → 15.72% |
| subscript | 35.21% → **42.92%** | 48.23% → **48.44%** | 17.50% → 17.71% |
| nested | 39.40% → **47.81%** | 50.61% → **51.31%** | 14.89% → 15.06% |
| superscript | 40.31% → **47.29%** | 52.98% → **53.72%** | 17.54% → 17.81% |
| fraction | 48.82% → **58.89%** | 58.78% → **60.39%** | 25.05% → 25.48% |
| root | 54.58% → **59.92%** | 61.83% → **62.60%** | 28.44% → 28.63% |
| plain | 69.59% → **71.40%** | 73.76% → **75.34%** | 37.05% → 37.84% |

重灾区排序（M2/M3 一致）：

1. **求和/积分**：上下限、`\sum`/`\int` 的结构和附属符号最容易丢；
2. **下标**：下标归属、下标内的下标、下标与基线符号混淆；
3. **嵌套**：多层分式/根式/上下标组合；
4. **上标**：指数位置、指数与下标互换；
5. 分式/根式相对好一些，plain 最好。

## 3. 长度维度：长公式是硬伤

| 目标 token 长度 | M2 零样本 | M3 LoRA |
| --- | ---: | ---: |
| <10 | 63.47% → 66.34% | 69.38% → 71.08% |
| 10–19 | 54.96% → 61.01% | 64.80% → 65.97% |
| 20–29 | 43.96% → 52.48% | 59.75% → 60.22% |
| ≥30 | 30.59% → **39.48%** | 41.65% → **42.08%** |

长公式不是简单的“输出被截断”：M2 只有 2/3,332 个 `finish_reason=length`，
M3 只有 1 个；`max_new_tokens=256` 不是主要瓶颈。更可能是长公式中的
符号数量、上下标层级和结构保持难度。

## 4. 错误类型

### 4.1 格式/别名（评测伪失败）

- 当前 v2 已包含层 A；v1 下 M2 的 34 个别名失败已修正（历史备份 `scored-v1/`）；
- 层 B 还能额外解释：M2 195/3,332、M3 37/3,332、M1 16/3,332；
- 层 B 不合并 `\ldots`/`\cdots`，也不折叠多 token 花括号。

典型例子：

```text
gold: q_{t}=2q
pred: q_t=2q

gold: \lim_{n\rightarrow\infty} ...
pred: \lim_{n\to\infty} ...

gold: ... \ldots ...
pred: ... \cdots ...
```

这些多数是布局/分组差异，不是模型“看错”；`\le`/`\leq` 是严格别名，
`\ldots`/`\cdots` 则是不同命令，不能混为一谈。层 A 已实施并重跑全部评分；
层 B 仍是诊断，不应直接替代主表。

### 4.2 真正的符号/结构错误

M2 在层 B 结构诊断后仍未解决的错误，编辑操作约：

```text
substitution 2716
deletion     1903
insertion    1584
```

M2 的删除/插入明显多于 M3，说明它更容易漏写或多写 token，而不仅是符号替换。

高频真实混淆（原始 token，含少量仍伴随其他错误的别名）：

```text
M2: n→m 103, X→x 56, ^→_ 53, _→^ 36, c→C 36, C→c 30,
    1→4 27, a→\alpha 26, s→S 23, r→x 22, z→2 20
M3: ^→_ 65, C→c 48, n→m 45, _→^ 38, m→n 35, x→X 27,
    X→x 26, P→p 23, V→v 19, a→\alpha 19, x→2 18,
    \alpha→x 18, \alpha→a 18
```

可归为四类：

1. **上下标附着/互换**：`^` ↔ `_`；
2. **大小写与近形符号**：`X/x`、`C/c`、`P/p`、`V/v`、`n/m`；
3. **Latin/Greek 混淆**：`a` ↔ `\alpha`、`r` ↔ `\gamma`、`B` ↔ `\beta`；
4. **漏写/多写 token**：长公式、嵌套结构中最明显。

### 4.3 两个 VLM 的共同盲区

M3 相对 M2 的好转：

```text
两者都对  1537
仅 M3 对   534
仅 M2 对   206
两者都错  1055
```

两者都错的 1,055 条中，标签分布（可多标签）：

```text
superscript 446, subscript 434, fraction 330, nested 253,
integral_sum 173, root 166, plain 178
```

长度分布：

```text
short(<10) 267, medium(10-19) 326, long(20-29) 225, very_long(>=30) 239
```

所以共同盲区不是单一结构，而是 **长/嵌套 + 上下标 + 求和积分** 的组合。

典型例子：

```text
gold: x_{k}xx_{k}+y_{k}yx_{k}
M2:   x_{k}x_{k}+y_{k}y_{k}
M3:   x_{k}x_{2_{k}}+y_{k}y_{2_{k}}

gold: R_{o}=\frac{(\frac{\beta+1}{\beta})r_{e}+(\beta+2+\frac{2}{\beta})r_{o}}{2+\frac{2}{\beta}}
M2:   k_{0}=\frac{\left(\frac{r^{2}+1}{r^{0}}\right)\gamma\epsilon+\cdots}{2+\frac{2}{r^{0}}}
M3:   t_{0}=\frac{(\frac{r^{p+1}}{p})x+(\frac{r^{p}+2+\frac{2}{p}}{2}x}{2+\frac{2}{p}}
```

## 5. 图像分辨率/时延是否主因？

- 宽度 <400 px：M2 53.72%，M3 63.59%；
- 宽度 400–799 px：M2 45.82%，M3 59.00%；
- 宽度 ≥800 px 样本很少（77 条），不足以单独下结论；
- 长宽比 ≥5：M2 49.04%，M3 61.00%，略低于平均，但不是主要因素；
- 生成 token 上限触发极少（见上）。

因此 **提高图像分辨率可能对长/宽公式有帮助，但不能解释大部分错误**；优先级低于
格式修正和结构/上下标问题。

## 6. 能否针对性优化 VLM？

可以，但必须区分“评测修复”与“模型优化”，且不能用官方 test 调参。

### P0：层 A 已实施，层 B 仍是诊断（不改模型）

- **层 A（严格命令别名）**：`\le`→`\leq`、`\ge`→`\geq`、`\ne`→`\neq`、
  `\to`→`\rightarrow`、`\lt`→`<`、`\gt`→`>`；
  **不包含** `\ldots`→`\cdots`（二者是不同命令/字形）。
- **层 B（广义结构诊断，非严格等价）**：层 A + 去掉 `\left/\right` +
  只折叠单 token 花括号；不折叠多 token 花括号；仍不合并省略号。

层 A 已写入 `latex-v2-strict` 并**重跑全部模型的 score**（预测不变，只重新评分），
旧评分保留在 `scored-v1/`。当前官方值：M1 28.57%、M2 52.31%、M3 62.15%。
层 B 诊断值：M1 29.05%、M2 58.16%、M3 63.27%；层 B 不替代主表。
这不是“模型变强”，而是区分严格别名与布局差异。

### P1：在 val884 上做 prompt/解码候选，不用 test

候选 A：格式约束 prompt

```text
Use standard LaTeX notation: \rightarrow, \leq, \geq, \cdots, \neq.
Put every subscript and superscript in explicit braces.
Preserve upper/lower case and Greek letters exactly.
Transcribe every sum/integral limit and every nested fraction/root.
Do not solve, simplify, or omit any symbol.
```

候选 B：结构强调 prompt

```text
Before writing, identify every fraction, root, subscript, superscript,
sum/integral limit, and nested group. Transcribe each group explicitly.
Never merge a subscript into the baseline symbol.
```

流程：在 val884（不是 test）上比较 M2/M3 的 Norm-EM、SER、NED、渲染率；
选择后再冻结新 prompt，并在**新的**冻结 test/独立照片上评估。不能把 E1 test
拿来选 prompt 后再用同一 test 报“提升”。

### P1：长/嵌套公式的输入预算

- 在 val 的 long/very_long 子集上比较 `image_max_pixels=262144` vs `1048576`；
- 仅当长公式的失败率明显下降才采用；
- 现有证据显示宽度影响有限，所以这是第二优先级，不要先做大规模 search。

### P2：LoRA 硬案例训练

如果后续允许重新训练 LoRA：

- 从 **train** 中选长/嵌套/上下标密集样本做 hard-case 采样；
- 不能用 val/test 失败样本训练；
- 训练后仍在 val 选模，再走新的冻结 test。

### 不建议

- 不建议用 E1 test 失败案例直接改 prompt 后在 E1 上宣称提升（test 泄漏）；
- 不建议用规则强行修公式内容（会改变模型预测，混淆识别与后处理）；
- 不建议把 M2/M3 的输出做数学化简；评估要求保留原式。

## 7. 当前结论

1. **M2 的“差”有相当一部分是布局/花括号/别名，而不是识别错误；但 `\ldots`/`\cdots` 这类不同命令不能算严格等价。**
2. 真正的重灾区是：**求和/积分、下标、嵌套、长公式、上下标附着、大小写/Greek 近形符号**。
3. M3 在所有这些结构上更好，但两者共同失败的 1,055 条说明长/嵌套仍是 VLM 的共同上限。
4. 层 A 已实施并重跑全部评分；下一步是用 val884 做格式/结构 prompt 候选，层 B
   作为诊断，不作为主表，最后在新的冻结 test 或 E2 上验证。
5. 在 E2 实拍数据完成前，不建议用官方 test 结果反向调 prompt；E1 结果应保持为冻结证据。
