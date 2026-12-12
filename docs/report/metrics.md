# 指标说明（Norm-EM / Raw EM / SER / NED 等）

本文解释 CogniVerse 报告和实验看板里的指标。所有指标都以**同一条 gold 标签**为分母；
失败预测不会从分母中删除。主指标是 **Norm-EM**；Raw EM、SER、NED、render、failure
是诊断指标，不能混成“准确率”。

## 1. 先看一个例子

Gold（真值）：

```latex
x^{2}+1
```

| 预测 | Raw EM | Norm-EM | 解释 |
| --- | ---: | ---: | --- |
| `x^{2}+1` | 1 | 1 | 字符串完全相同，规范化后也相同 |
| `x^2+1` | 0 | 1 | 空格/括号写法不同，规范化后 token 相同 |
| `$x^{2}+1$` | 0 | 1 | 外层 `$` 被规范化去掉 |
| `x^{2}-1` | 0 | 0 | 符号错，规范化后仍不同 |

## 2. Norm-EM（Normalized Exact Match，规范化精确匹配）

**一句话：去掉格式差异后，预测的 LaTeX token 序列是否与真值完全相同。**

数据准备/显示使用 `latex-v1`；当前评分使用 `latex-v2-strict`（层 A 严格别名）。
`latex-v1` 的规则如下：

- 去掉 `$...$`、`$$...$$`、`\(...\)`、`\[...\]` 和 Markdown 代码围栏；
- 去掉数学区无意义空白；
- `\dfrac` 视为 `\frac`；
- 保留 control word、转义符、文本区空白；
- 数字逐字符切分。

然后比较预测 token 序列与 gold token 序列：

```text
Norm-EM = 规范化后完全相同的样本数 / 全部样本数
```

**越高越好，100% 表示全对。** 它是本项目主表指标；失败、超时、无法解析都算错。
注意：Norm-EM 是**词法规范化精确匹配**，不是官方 CROHME 结构 ExpRate（SymLG 树/关系）。

## 3. Raw EM（Raw Exact Match，原始精确匹配）

**一句话：模型原始输出字符串是否与 gold 原始字符串逐字符完全相同。**

```text
Raw EM = raw_output == latex_raw 的样本数 / 全部样本数
```

它非常严格：多一个空格、外层 `$`、换行或 Markdown 包裹都会判错。因此：

- BTTR 输出通常没有外层包装，Raw EM 可能与 Norm-EM 相同；
- Qwen 常输出 `$...$` 或 `$$...$$`，Raw EM 会很低，但规范化后 Norm-EM 正常。

**Raw EM 用来观察格式合规性，不作为主准确率。** 不能因为 Qwen Raw EM 低就说它“识别得差”。

## 4. SER（Symbol Error Rate，符号错误率）

**一句话：把预测和真值都切成 LaTeX token，计算编辑距离总和，再除以真值 token 总数。**

```text
SER = Σ Levenshtein(pred_tokens, gold_tokens) / Σ len(gold_tokens)
```

- 插入、删除、替换都算 1 个编辑；
- **越低越好，0 表示没有符号编辑**；
- 分母是全体 gold token 数，因此长公式权重大；
- 失败预测按空序列参与，可能使 SER 偏高；SER 可能超过 100%（预测大量多余 token 时）。

SER 是“部分正确”的诊断：即使整式不 exact，SER 低说明大部分符号是对的。

## 5. NED（Normalized Edit Distance，归一化编辑距离）

**一句话：逐样本计算编辑距离，再除以该样本较长序列的长度，最后对所有样本取平均。**

```text
NED_i = Levenshtein(pred_tokens_i, gold_tokens_i) / max(len(pred_i), len(gold_i))
NED  = mean(NED_i)
```

- **越低越好，0 表示完全相同，1 表示完全对不上**；
- 每个样本权重相同，不会被长公式主导；
- 失败预测按空序列参与；
- NED 与 SER 的区别：SER 是全局 token 加权，NED 是逐样本平均。

## 6. Render rate（可渲染率）

**一句话：预测的 LaTeX 能否被 KaTeX 0.19.1 渲染出来。**

```text
Render rate = 可渲染的非空预测数 / 全部样本数
```

它只说明“像不像合法 LaTeX”，**不是识别正确率**。一个错误公式也可能 render 成功。
KaTeX 使用 `trust=false`，拒绝不安全宏；渲染失败会计入 `failure` 诊断。

## 7. Failure rate（失败率）

**一句话：预测状态不是 `ok` 的样本比例。**

包括：

- `invalid`：LaTeX 解析/规范化失败；
- `timeout`：超过单样本推理时限；
- `error`：模型/图片/内部错误；
- `TRUNCATED`：输出达到长度上限；
- `MISSING_PREDICTION`：评分时缺预测。

失败样本**保留在分母中并算错**；不会为了“好看”删除失败样本。

## 8. p50 / p95 时延

- **p50**：一半样本的推理时延不超过该值，即中位数；
- **p95**：95% 样本的推理时延不超过该值，反映长尾/慢样本。

单位是毫秒；口径是**单卡、batch=1、固定模型**的 runner 推理时延，包含图像预处理和
模型调用，不包含 Web 网络、端口转发或页面渲染时间。不同模型/不同硬件不可直接横比。

## 9. 格式敏感性说明

历史 `latex-v1` 是词法比较，会保留 `{}` token，也不合并严格别名。因此：

```text
gold: q_{t}=2q
pred: q_t=2q
```

在 v1 下算错，但属于布局/分组差异。需要区分两层：

- **层 A 严格命令别名**：`\le`↔`\leq`（都是 ≤）、`\ge`↔`\geq`、
  `\ne`↔`\neq`、`\to`↔`\rightarrow`、`\lt`↔`<`、`\gt`↔`>`。
  **`\le` 不是严格小于；`\lt` 才是。**
- **层 B 广义结构诊断（非严格等价）**：层 A + `\left/\right` + 单 token 花括号；
  **不合并 `\ldots`/`\cdots`**（低省略号 vs 居中省略号，不同命令/字形）。

当前官方 v2（层 A）已重跑全部评分：M2 **52.31%**、M3 **62.15%**、BTTR **28.57%**；
v1 备份在 `scored-v1/`。v1 下 M2 有 34/3,332 个失败只由层 A 解释；层 B 在 v2 基础上
还能额外解释 M2 195 个、M3 37 个、M1 16 个失败。层 B 诊断值 M2 58.16%、
M3 63.27%、BTTR 29.05%。

**层 A 已是当前主表**；层 B 仍是诊断，不能直接替代主表，也不能只给某一个模型
单独“加分”。严格等价性审计见
[LaTeX 等价性审计](latex-equivalence.md)，失败案例见
[E1 失败分析](failure_analysis.md)。

## 10. 报告里怎么用

- 主表：**Norm-EM**；
- 格式/包装问题：看 **Raw EM** 与 `strict_output_rate`；
- 部分正确程度：看 **SER / NED**；
- 输出合法性：看 **Render rate / Failure rate**；
- 成本：看 **p50 / p95** 和显存；
- 官方结构指标：单独列 **SymLG ExpRate**（本仓库尚未全量运行，标 `NOT_RUN`）。

不能把 Raw EM、Render rate 或 SER 单独当作“准确率”宣传；也不能把不同 split
（val / test2014 / photo_test）的数字直接混在一起。
