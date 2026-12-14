# E2：490 条真实手写照片评测结果与分析

日期：2026-12-12（2026-12-14 补充 E2-B）。范围：`photo_test` 冻结 manifest（490 条，7 位成员各 70 条）；E2-B 210 条补充测试见 §12。
本报告只分析已落盘的 `predictions.jsonl`、`run_meta.json` 和 `scored/`，不修改预测、
不修补答案、不在 photo_test 上调参。

## 1. 执行状态

| 项目 | 状态 |
| --- | --- |
| E2 主实验（M1/M2/M3） | **完成**，每个 run 490/490 条 |
| E2-AUX（seed7） | 第一次运行在 295/490 处因会话结束中断；已 `--resume` 恢复并完成，490/490 条、已评分 |
| 测试数据 | `data/manifests/photo_test.jsonl`，490 行 |
| manifest SHA-256 | `84861f986a879c91dc6ada2b0960f948acdd852c4d1aa3f2deb89df816f5f1d8` |
| 冻结计划 SHA-256 | `0de1ca40c31a580182f97a7a453a606fbaf5d89f9a848a0b51e3a4865a61c8b0` |
| 指标口径 | `latex-v2-strict`（层 A）Norm-EM |
| 运行方式 | `CONFIRM=E2 GPU_ID=0 MODELS="bttr qwen3vl_zero qwen3vl_lora bttr_seed7" scripts/run_phase5_e2.sh` |

E2 主实验的 3 个 run：

```text
results/runs/phase5-e2-bttr-photo_test/
results/runs/phase5-e2-qwen3vl_zero-photo_test/
results/runs/phase5-e2-qwen3vl_lora-photo_test/
```

seed7 附录 run：

```text
results/runs/phase5-e2-bttr_seed7-photo_test/
```

## 2. 冻结的输入处理

数据层对所有模型一致：导入时做 EXIF 方向校正、RGB 转换、canonical PNG 保存；
不裁剪、不统一缩放、不做全局二值化。

| 模型 | 配置 | 输入处理 |
| --- | --- | --- |
| M1 BTTR | `configs/bttr_photo.yaml` | **`binarize: always`**：背景归一化 → Otsu → 黑底白字 → `max_width=450` |
| M2 Qwen 零样本 | `configs/vlm_zero.yaml` | RGB 原图；processor 按 65,536–262,144 像素预算等比缩放；**不二值化** |
| M3 Qwen LoRA | `configs/vlm_lora.yaml` | 同 M2；**不二值化** |
| AUX BTTR seed7 | `configs/bttr_seed7.yaml` | 同伴预处理：边缘极性、单行高 100、全局 Otsu |

M1 使用 `always` 而不是 Web 的 `auto`：`auto` 会跳过 93/490 张高对比照片，其中 37 张
宽度 >450，导致这 93 张不走 `max_width`。内部 16 张 val + 16 张照片模拟验证中，
`auto` 与 `always` 的 BTTR exact 均为 9/16 clean、9/16 photo，逐样本一致；
证据见 `reports/phase5/preprocess_ablation_auto_vs_always.json`。

## 3. 主结果

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | **16.73%** | 0.00% | 48.93% | 42.81% | 85.10% | 15.10% | 2,133.5 | 3,915.5 |
| M2 Qwen 零样本 | **62.45%** | 8.78% | 6.44% | 7.03% | 99.80% | 0.20% | 839.5 | 1,755.2 |
| M3 Qwen LoRA | **83.67%** | 83.67% | 2.15% | 2.39% | 100.00% | 0.00% | 1,215.6 | 2,300.9 |

关键观察：

1. **M3 在实拍照片上明显最强**：Norm-EM 83.67%，Raw EM 与 Norm-EM 相同，
   render 100%，failure 0。输出格式非常稳定。
2. **M2 的主要损失来自格式，不是内容**：strict Norm-EM 62.45%，但去掉
   `\left/\right`、`\limits`、`\,` 等布局/间距控制后的诊断匹配为 74.90%，
   有 61 条是格式差异造成的 strict 失败。
3. **BTTR 仍然不适合真实照片**：16.73%，Raw EM 0，15.10% 失败；
   74 条 invalid 中 72 条是 `UNBALANCED_BRACES`，1 条 `RENDER_SYNTAX`，
   1 条 `TRUNCATED`。二值化改善了对比度，但没有消除手写/拍摄域偏移。
4. 延迟受共享 GPU 影响（GPU 0 同时运行其他用户 vLLM），不能把 p50/p95 当作
   模型本身的速度结论。

## 4. 与 E1 官方 test 的对比

| 模型 | E1 官方 test 合并 | E2 photo_test | 差值 |
| --- | ---: | ---: | ---: |
| M1 BTTR | 28.57% | 16.73% | **−11.84 pp** |
| M2 Qwen 零样本 | 52.31% | 62.45% | **+10.14 pp** |
| M3 Qwen LoRA | 62.15% | 83.67% | **+21.52 pp** |
| AUX BTTR seed7 | 31.45% (E1-AUX) | 6.33% (E2-AUX) | **−25.12 pp** |

seed7 的 E1-AUX 与 E2-AUX 使用不同预处理（官方 test 用 legacy inversion；实拍用
partner edge/Otsu），且官方 test 是 CROHME 分布，因此这两列只作附录对照，
不能说明 seed7 在照片上“退化”了 25 pp 是模型本身变化。

**不能把这两列当成同一分布的绝对提升。** `photo_test` 的 490 条公式全部取自
CROHME 官方 **train** 的唯一标签，且限定为单行、BTTR 词表内公式；照片是 7 位成员
摆拍/裁剪的干净图像，不含官方 test 中的复杂版面、离群书写和分割困难。E1 的
CROHME 官方 test 更接近真实比赛分布。

因此更准确的表述是：

- 在“干净、单行、成员协作拍摄”的受控照片集上，VLM 明显强于 BTTR；
- BTTR 在 CROHME 域内尚可，但迁移到真实照片仍然失败；
- E2 数值不能替代 E1 官方 test，也不能据此宣称模型在任意真实场景达到 83%。

## 5. 分组结果

### 5.1 按书写成员（Norm-EM）

| 模型 | member1 | member2 | member3 | member4 | member5 | member6 | member7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 18.57% | 28.57% | 4.29% | 10.00% | 20.00% | 21.43% | 14.29% |
| M2 零样本 | 68.57% | 61.43% | 51.43% | 62.86% | 74.29% | 45.71% | 72.86% |
| M3 LoRA | 85.71% | 75.71% | 77.14% | 95.71% | 90.00% | 77.14% | 84.29% |

M3 在 7 位成员上均 ≥75.71%；member4 最高（95.71%），member2/member6 较低
（75.71%/77.14%）。M2 的 member6 只有 45.71%，说明书写风格/照片质量仍有明显
writer 间差异；BTTR 的 member3 只有 4.29%。

### 5.2 按公式类别（Norm-EM）

| 类别 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| 分式与分式运算 | 70 | 18.57% | 68.57% | 87.14% |
| 根式与幂 | 70 | 15.71% | 52.86% | 78.57% |
| 上下标与求和/积分 | 70 | 12.86% | 42.86% | 75.71% |
| 上标与指数 | 70 | 15.71% | 71.43% | 85.71% |
| 下标与基础方程 | 70 | 20.00% | 52.86% | 87.14% |
| 复杂嵌套 | 70 | 10.00% | 64.29% | 81.43% |
| 基础表达式与不等式 | 70 | 24.29% | 84.29% | 90.00% |

M3 最低的是“上下标与求和/积分”75.71%，其次是“根式与幂”78.57%；
M2 最低也是“上下标与求和/积分”42.86%，其次是“根式/下标”52.86%。
这与 E1 的失败热点一致：积分/求和、上下标仍是主要难点。

### 5.3 按结构标签（Norm-EM，n≥70）

| 标签 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| plain | 70 | 24.29% | 84.29% | 90.00% |
| fraction | 132 | 15.91% | 66.67% | 84.85% |
| root | 107 | 16.82% | 59.81% | 84.11% |
| superscript | 211 | 11.85% | 57.82% | 79.15% |
| subscript | 180 | 11.67% | 48.33% | 80.00% |
| integral_sum | 77 | 11.69% | 42.86% | 71.43% |
| nested | 70 | 10.00% | 64.29% | 81.43% |

### 5.4 按 token 长度（Norm-EM）

| 长度 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| <10 | 109 | 21.10% | 62.39% | 83.49% |
| 10–14 | 126 | 19.05% | 62.70% | 83.33% |
| 15–19 | 96 | 19.79% | 61.46% | 86.46% |
| 20–29 | 118 | 11.86% | 65.25% | 80.51% |
| 30+ | 41 | 4.88% | 56.10% | 87.80% |

BTTR 随长度增加明显退化（21.10% → 4.88%）；M2 相对平稳；M3 在 30+ 子集为
87.80%，但该子集只有 41 条，不能过度解读。

## 6. 错误分析

### 6.1 错误规模

| 模型 | 错误数 | 错误编辑中位数 | ≤1 edit | ≤2 edits | invalid |
| --- | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 408 | 6.5 | 61 | 105 | 74 |
| M2 零样本 | 184 | 2.0 | 60 | 122 | 1 |
| M3 LoRA | 80 | 1.0 | 42 | 61 | 0 |

M3 的 80 条错误中 42 条只差一个 token，61 条只差 ≤2 个 token；错误主要是
大小写/相似符号，而不是结构崩溃。

### 6.2 格式诊断（非官方指标）

| 模型 | strict Norm-EM | structural 诊断 | format 诊断 | 仅格式失败 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 16.73% | 16.73% | 16.94% | 1 |
| M2 零样本 | 62.45% | 71.84% | 74.90% | 61 |
| M3 LoRA | 83.67% | 83.67% | 84.29% | 3 |

`structural` 去掉 `\left/\right` 与单 token 花括号；`format` 另外去掉
`\limits` 和 `\,` 等间距控制。两者都只是诊断，不是官方等价性，不能写进主表。
结论：M2 的严格指标被格式压低约 12.4 pp；M3 几乎不受格式影响。

### 6.3 代表性错误

| 模型 | 样本 | 目标 | 预测 | 说明 |
| --- | --- | --- | --- | --- |
| M1 | 0001 | `uv=-\frac{5}{9}` | `u_{p}=\frac{5}{q}` | 上下标/数字混淆 |
| M1 | 0003 | `S_{n}=\sum_{k=1}^{n}a_{k}` | `s_{n}=\sum_{k=1}^{p}f_{k}` | 结构接近但符号错 |
| M1 | 0008 | `y=f(a)+...` | `i=\frac{i-i+\cdots+\cdots+i}{i-i}(...-x)` | 长公式退化为重复模式 |
| M2 | 0015 | `r=\frac{p}{2\pi}` | `r=\frac{P}{2\pi}` | 大小写 |
| M2 | 0019 | `y(0)=\alpha_{1}` | `y(0)=a_1` | α→a |
| M2 | 0022 | `\sin(\frac{\pi}{3})=...` | `\sin\left(...\right)=...` | 纯格式 |
| M3 | 0012 | `(1-j)l_{1}=c-jb` | `(1-j)L_{1}=C-jb` | l/L、c/C |
| M3 | 0017 | `\int^{H}_{\sigma-n}4dg_{j}` | `\int^{H}_{\theta-n}4dg_{i}` | σ/θ、j/i |
| M3 | 0029 | `G-M\leq\frac{I}{\pi}` | `G-M\leq\frac{1}{\pi}` | I→1 |

LoRA 的 top token substitutions：

```text
x -> X (22)   X -> x (5)   p -> P (3)   q -> 2 (3)   j -> i (2)   i -> j (2)
\alpha -> x (2)   q -> g (2)   \alpha -> a (2)   9 -> q (2)   f -> t (2)
```

零样本的 top substitutions：

```text
X -> x (20)   o -> 0 (7)   p -> P (4)   q -> 9 (4)   z -> 2 (4)
\alpha -> a (3)   C -> c (3)   s -> S (3)   ... 
```

这些错误提示：**大小写、相似字形、上下标位置**是 VLM 剩余误差的主要来源；
不应在 photo_test 上调参，若要改进应在 val/hard_dev 上选方案后再冻结评测。

### 6.4 模型互补性

| 对比 | 都对 | 仅前者对 | 仅后者对 | 都错 |
| --- | ---: | ---: | ---: | ---: |
| BTTR vs 零样本 | 59 | 23 | 247 | 161 |
| BTTR vs LoRA | 71 | 11 | 339 | 69 |
| 零样本 vs LoRA | 288 | 18 | 122 | 62 |

三个模型都对 58 条；LoRA 单独修复了 122 条零样本错误，零样本单独修复 18 条。
BTTR 相对 LoRA 只有 11 条独有正确，几乎不提供互补价值。

### 6.5 配对 bootstrap（按 writer 聚类）

| 对比 | 差值 | 95% CI（writer cluster） |
| --- | ---: | --- |
| M2 − M1 | +45.71 pp | [36.73, 53.27] |
| M3 − M1 | +66.94 pp | [58.16, 75.11] |
| M3 − M2 | +21.22 pp | [15.51, 27.35] |

样本级 bootstrap 的 CI 更窄（约 ±5 pp），但 photo_test 只有 7 位 writer，
writer-cluster CI 更保守，报告采用后者作为主要不确定性描述。

## 7. E2-AUX：seed7 附录

seed7 第一次运行在 295/490 中断，使用 `--resume` 恢复后完成 490/490 并评分；
`--resume` 校验了 plan 与原 run 一致，预测没有重复或缺口。

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AUX BTTR seed7 | **6.33%** | 0.00% | 126.96% | 62.46% | 68.57% | 33.06% | 2,683.6 | 14,058.6 |

`SER > 100%` 是因为大量插入 token（输出长度超过目标），不是计算错误；
它进一步说明 seed7 在本数据上出现了结构退化，而不是少量符号替换。

失败码：`UNBALANCED_BRACES=150`、`TRUNCATED=8`、`RENDER_SYNTAX=4`；
158/490（32.2%）为 invalid。459 条错误的中位编辑距离为 14，平均 22.29，
明显高于 M1（中位 6.5）——不是“差一点”，而是大量输出退化为重复/不平衡结构。

按图片宽度分组：

| 宽度 | n | Norm-EM | Failure |
| --- | ---: | ---: | ---: |
| ≤450 | 182 | 11.54% | 17.03% |
| 451–800 | 88 | 6.82% | 27.27% |
| 801–1200 | 96 | 0.00% | 38.54% |
| >1200 | 124 | 3.23% | 53.23% |

按成员：

| 模型 | member1 | member2 | member3 | member4 | member5 | member6 | member7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| seed7 | 4.29% | 11.43% | 2.86% | 0.00% | 0.00% | 14.29% | 11.43% |

**解释**：seed7 的同伴预处理只在 `height>120` 且宽高比 ≥3 时把图像缩到高 100；
本数据大量照片宽高比在 2–3 之间（例如 1836×856、1708×552），不会被缩放，
BTTR 直接处理超大输入，输出重复 `i/f/∞` 模式并产生 unbalanced braces。
宽度越大，失败率越高（>1200 宽时 53.23% 失败）。这属于“同伴预处理 + 模型”
在本数据上的域/尺度不匹配；seed7 的 E2-AUX 结果因此只作为附录，不进入
M1/M2/M3 主表，也不据此修改已冻结的主实验。

代表性失败：

```text
photo_test_0001  gold: uv=-\frac{5}{9}
                  pred: A_{a}A_{b}A}A_{a_{f}\beta_{a}=\infty}^{\infty}f^{2}}{f}   (invalid)
photo_test_0002  gold: -a-b\sqrt{2}
                  pred: \lim_{f\rightarrow\infty}f_{\infty}A_{\infty}f_{\infty}... (ok, 但内容错误)
photo_test_0008  gold: y=f(a)+\frac{f(c)-f(a)}{c-a}(x-a)
                  pred: \cdots=i\cdot ij\cdot i\sin iji                           (ok, 但结构崩溃)
```

## 8. 有效性边界

1. **公式标签与 adapter 训练集重叠。** 490 条公式全部来自官方 train；其中
   459/490（93.67%）的标签出现在同伴 adapter 的 `train` manifest 中，31 条不在
   adapter train（但 51 条出现在 adapter val、19 条出现在 prompt-dev，整体
   490/490 在 8,835 条官方 train 池内）。这是**标签级**重叠，不是照片级重叠：
   照片是成员新写的，不是 CROHME 原图。
2. 但在 31 条 adapter-train 未见标签上，M3 仍为 80.65%、M2 为 74.19%、
   M1 为 9.68%（n=31，CI 很宽）。分组对比更能说明问题：在 adapter 已见的
   459 条上，M3 比 M2 高 22.22 pp（83.88% vs 61.66%）；在 31 条未见的标签上，
   差距缩小到 6.45 pp（80.65% vs 74.19%）。因此 M3 的高分有一部分来自标签
   熟悉度，但不能简单归因于“背过答案”；31 条子集太小，不能单独下强结论。
3. photo_test 只包含单行、BTTR 词表内公式；不含矩阵、多行、复杂版面。
   它是“受控真实照片”测试，不是 CROHME 官方 test 的替代。
4. 7 位 writer × 70 条，writer 间差异明显；writer-cluster bootstrap 只有 7 个
   聚类，区间较宽。
5. M3 是同伴外部 adapter，训练划分为 8,194/441/200，与本仓库 Phase 1 split
   不同；不能把 M3 说成本仓库自己训练的 Phase 4 结果。
6. M1 的 E2 预处理（`bttr_photo.yaml`，all-binaried）与 E1（`bttr.yaml`，
   no binarization）不同；这是为真实照片设定的冻结 profile，报告中必须披露。
7. 单 seed、单次评测；p50/p95 受共享 GPU 影响，不作为模型速度结论。
8. seed7 的 E2-AUX 使用同伴 `partner` 预处理，只在宽高比 ≥3 时缩到高 100；
   本数据大量 2–3 宽高比的大图不缩放，导致 33.06% failure。该结果只描述
   “seed7 + 同伴预处理”这一冻结组合，不是 seed7 checkpoint 的纯模型能力上限；
   若要公平比较，应在 val 上设计统一的照片预处理后再独立验证，不能拿
   photo_test 反复调预处理。

## 8.1 为什么当前 490 条来自官方 train，是否应改用官方 test

### 当前选择

`scripts/generate_photo_test_490.py` 只读取本仓库的 `data/manifests/train.jsonl`，
并施加以下约束：

- 6–35 tokens，单行；
- 全部 token 在 BTTR 词表内；
- 排除 `\begin/\end`、`\left/\right`、`\\` 等结构；
- 排除小数/逗号、非常见函数缩写等可读性问题；
- 按“字母数字变量折叠后的结构 shape”去重，每个 shape 只取一个代表；
- 7 类 ×70 条，保证类别基本均衡。

这样做的目的，是让 `photo_test` 成为一个**控制公式分布、只改变图像域**的实拍测试：
BTTR 不会因为词表外符号或多行结构直接失败，M1/M2/M3 的差异主要来自
“真实照片 vs CROHME 图像”。代价是：490 条公式全部来自官方 train，M3 的
adapter 训练 manifest 覆盖其中 **459/490（93.67%）** 的标签。

### 对 M3 的影响

- 在 adapter 已见的 459 条上：M3 83.88%、M2 61.66%，M3−M2 = **+22.22 pp**。
- 在 adapter 未见的 31 条上：M3 80.65%、M2 74.19%，M3−M2 = **+6.45 pp**。
- 因此 83.67% 的绝对值和“M3 大幅领先 M2”的幅度都可能被标签熟悉度抬高；
  但 M3 在 31 条未见标签上仍高于 M2，不能简单说成“背答案”。31 条样本太小，
  区间很宽，不能作为强泛化结论。

M2 是零样本，未在 CROHME train 上训练，因此它的 62.45% 不受“标签在
adapter train 中”这一特定偏差影响；但当前照片本身干净、单行、摆拍，M2 的
绝对值也会高于官方 test。

### 如果改用官方 test 公式

按与当前清单相同的单行/BTTR 词表过滤，官方 test 的并集有：

```text
1,692 个候选公式、1,477 个结构 shape
排除 adapter train/val 与本仓库 train 的标签后：
1,678 个候选、1,471 个 shape
分类 shape 数：A 231, B 74, C 218, D 287, E 186, F 289, G 186
```

官方 test 本身也有少量标签出现在 adapter train：test2014 26 个、test2016 15 个、
test2019 2 个；E2-B 应显式排除这些标签，不能假设“官方 test 公式天然训练不相交”。

因此做一个 **训练公式不相交** 的 7×70 实拍集在数量上可行，但：

- **B 类（根式）只有 74 个 shape**，做 70 条会几乎用尽全部根式 shape，多样性变差；
- 官方 test 的公式与 E1 **共享标签分布**；它不是“与 E1 独立”的公式集，
  只能做到“与模型训练不相交”；
- 需要重新拍 490 张照片，成本高；
- 一旦用 E2-B 的结果调 prompt/预处理，就会间接污染 E1 的官方 test 结论，
  因此 E2-B 必须冻结、只用于最终报告。

### 建议

1. **当前 E2 结果保留**，但报告/PPT 明确写成“公式来自官方 train 的受控实拍集”，
   不能说成“未见公式泛化”或“完全独立的真实场景”。
2. 如果时间允许，增加一个 **E2-B：训练公式不相交的小规模实拍集**：
   - 从官方 test 并集中按同样过滤抽取，排除 adapter/本仓库 train 标签；
   - 建议 70–140 条（7 人 ×10–20），而不是再拍 490 条；
   - 单独冻结 manifest、单独报告，不替换当前 E2，不与 E1 混表；
   - 若要覆盖 7 类，B 类 shape 只有 74 个，70 条已接近上限，建议按类别
     可用 shape 数分配，而不是强行 10/类。
3. 如果时间不足，**至少保留 31 条 adapter-unseen 的分层分析**，并在报告中
   明确 83.67% 的乐观偏差；这比悄悄把 train 公式集当泛化集更可信。

**2026-12-14 更新**：210 条 test-only 照片已导入独立 data root 并完成 E2-B
三模型评测；M1/M2/M3 Norm-EM 为 **17.62%/60.00%/73.33%**。它不替换当前 E2，
完整结果见 §12 与 [E2-B 报告](e2b_photo_test_210_results.md)。

## 9. 当前结论

1. **在这批受控实拍照片上，M3 LoRA 明显最好（83.67%），M2 零样本次之
   （62.45%），主表中的 M1 BTTR 最差（16.73%）。** 三模型差距远大于 E1 官方 test；seed7 作为附录更低（6.33%）。
2. **BTTR 的二值化是必要的，但不足以解决真实照片问题。** 它把输入极性/对比度
   拉回训练分布，却仍有 15.10% 非法输出和大量结构错误；照片场景应优先使用 VLM。
3. **零样本的主要短板是输出格式和大小写，而不是完全不会识别。** strict
   Norm-EM 62.45%，格式诊断 74.90%；61 条错误仅由 `\left/\right`、`\limits`、
   `\,` 等造成。
4. **LoRA 的剩余错误主要是单 token 的大小写/相似符号混淆**（x↔X、p↔P、j↔i、
   α→a 等）；80 条错误中 42 条只差 1 个 token。
5. **photo_test 比官方 test 更“干净”**：VLM 分数上升、BTTR 下降，说明照片
   采集质量和公式选择改变了难度分布；E2 不能替代 E1，也不能据此宣称模型在
   任意真实场景达到 83%。
6. 积分/求和、上下标、根式仍是所有模型的主要薄弱结构；这与 E1 失败分析一致。
7. **M3 的优势有一部分来自标签熟悉度**：在 adapter train 已见的 459 条公式上
   M3−M2 = +22.22 pp，在 31 条未见标签上只有 +6.45 pp（80.65% vs 74.19%）。
   31 条太小，不能把 6.45 pp 当成稳定的泛化差距，但足以说明 83.67% 不应被
   解释为“完全公式无关”的泛化性能。
8. **seed7 在这批照片上反而明显差于 M1（6.33% vs 16.73%）**，主要不是模型
   本身比 M1 弱，而是同伴预处理没有对宽高比 2–3 的大图做高度/宽度归一化；
   宽度 >1200 时失败率 53.23%。这说明“官方 test 上更好的 checkpoint”不能
   自动迁移到真实照片，预处理/尺度同样关键。seed7 只保留为 E2-AUX 附录。

## 10. 后续待办

### 必须完成（P0）

1. **E3 结构/长度分组与失败案例人工复核**：把 E2 的 80 条 LoRA 错误、184 条
   零样本错误、408 条 BTTR 错误、459 条 seed7 错误按 writer/category/tag 和
   错误类型整理；人工确认是否存在照片/标签本身的问题（错拍、漏拍、公式与编号
   不符），并区分模型错误与数据错误。
2. **Phase 7 报告/PPT/讲稿**：把 E1 官方 test、E2 实拍、Web demo、数据/训练/
   评测流程写成最终技术报告；制作 10 分钟 PPT 和讲稿；完成最终验收清单
   （PASS/FAIL/BLOCKED/NOT_RUN）。
3. **同步交付物**：更新 README、`docs/report/experiment_findings.md`、
   `docs/progress/phase5.md`、实验看板、`results/summary`，确保所有数字可回溯到
   run_meta + predictions。

### 建议完成（P1）

4. **E2-B：训练公式不相交的补充实拍集（已完成）**：210 条（7 人 ×30）
   已导入并完成三模型评测；结果见 §12。后续可扩展更多 writer/公式，或补
   官方 SymLG 口径；不替换当前 E2，不用于调参。
5. **E5 合成退化鲁棒性**（预算允许）：在冻结的 val/test 子集上做模糊、噪声、
   低分辨率、透视等退化，比较 M1/M2/M3；只做诊断，不用于 photo_test 调参。
6. **错误类型专项分析**：大小写/相似字形（x/X、p/P、j/i、α/a、9/q）是否能通过
   后处理或约束解码改善；必须先在 val/hard_dev 上选择方案，再在独立集合验证。
7. **人工复核 20–30 条 LoRA 错误**：确认是模型识别问题还是照片本身歧义；
   如果是照片/编号问题，记录在数据质量附录，不修改已冻结 manifest。

### 可选（P2）

8. 为 E2 生成静态结果页/看板快照；当前 live dashboard 已能读取 4 个 E2 run。
9. 若时间允许，补充 seed7 与 M1 的逐样本对照，说明“同伴模型 + 同伴预处理”
   在照片上的差异，但继续保持附录定位。

## 11. 证据索引

```text
data/manifests/photo_test.jsonl
data/photo_test/fingerprint.json
results/runs/phase5-e2-bttr-photo_test/
results/runs/phase5-e2-qwen3vl_zero-photo_test/
results/runs/phase5-e2-qwen3vl_lora-photo_test/
results/runs/phase5-e2-bttr_seed7-photo_test/
results/summary/e2_photo_test_results.json
results/summary/e2_photo_test_results.csv
reports/phase5/e2_error_cases.csv
reports/phase5/phase5-e2-*.log
reports/phase5/preprocess_ablation_auto_vs_always.json
reports/phase5/web-dashboard-e2-complete.json
configs/bttr_photo.yaml
scripts/analyze_e2_photo_test.py
```

## 12. E2-B：210 条训练公式不相交补充实拍（2026-12-14）

E2-B 使用官方 test2014/2016/2019 标签生成的 210 条 test-only 公式，7 人 ×30，
7 类 ×30；显式排除了 adapter train/val/dev、本仓库 train/val 和原 490 条
photo_test 的标签。照片导入独立 data root，原 490 条 manifest/fingerprint/图片
未改动；与训练池标签重叠 **0/210**。三模型串行在共享 GPU 0 上完成，各 210/210。

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | **17.62%** | 0.00% | 47.13% | 42.95% | 84.76% | 15.24% |
| M2 Qwen 零样本 | **60.00%** | 9.52% | 8.37% | 8.47% | 100.00% | 0.00% |
| M3 Qwen LoRA | **73.33%** | 73.33% | 5.24% | 5.94% | 100.00% | 0.00% |

writer-cluster bootstrap：M2−M1 +42.38 pp [34.29,51.43]；M3−M1 +55.71 pp
[48.10,63.81]；M3−M2 +13.33 pp [10.00,16.19]。

与 E2 490 相比，M1 +0.89 pp、M2 −2.45 pp、M3 **−10.34 pp**。M3 的下降说明
E2 的 83.67% 有一部分来自公式熟悉度；但 M3 仍显著高于 M2，LoRA 的增益不全是
“背答案”。完整分组、错误分析与数据边界见
[E2-B 报告](e2b_photo_test_210_results.md)；证据：
`results/summary/e2b_photo_test_210_results.json`、
`reports/phase5/e2b_error_cases.csv`、`reports/phase5/e2b_completeness.json`。
`photo_test_210_0112` 有 1 条疑似照片/gold 不一致（gold 为 gamma、照片更像 r），
保留在分母中，不修改、不剔除。
