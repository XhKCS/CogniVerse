# E2-B：210 条训练公式不相交实拍评测

日期：2026-12-14。范围：独立 data root
`data/photo_test/testonly_210/data_root/`，210 条 test-only 公式照片，7 位成员
各 30 条。逻辑 split 仍为 `photo_test`，但原 490 条 `photo_test` 的 manifest、
fingerprint 和图片完全不变。

本报告只分析已冻结的 `predictions.jsonl`、`run_meta.json` 和 `scored/`，不修改
预测、不修补 gold、不在本测试集上调 prompt、阈值、预处理或 checkpoint 选择。

## 1. 执行状态

| 项目 | 状态 |
| --- | --- |
| 210 张照片导入 | **完成**（2026-12-14） |
| 数据审计 | **PASS**（210/210；见下） |
| 视觉 QA | 210 张全部检查；1 条疑似 gold/照片不一致，保留不改 |
| M1 / M2 / M3 推理与评分 | **完成**：3 个 run，各 210/210 |
| 完整性检查 | **PASS**：`reports/phase5/e2b_completeness.json` |
| 测试集用途 | test-only；未用于训练、选模、prompt/阈值/预处理调参 |

运行方式：用户明确授权在共享 GPU 0 上**串行**运行三个模型，每次只加载一个模型；
脚本仍要求至少 24 GB 空闲显存，没有终止或修改其他用户的 vLLM 进程。推理命令等价于：

```bash
CONFIRM=E2B GPU_ID=0 MIN_FREE_MIB=24000 MAX_UTIL=100 scripts/run_phase5_e2b.sh
```

## 2. 数据与导入

公式清单来自 CROHME 官方 test2014/2016/2019 标签，仅使用标签，不使用官方
test 图片；已排除 adapter train/val/dev_prompt、本仓库 train/val 和原 490 条
`photo_test` 的标签。清单为 210 条唯一公式，7 位成员各 30 条、7 个类别各 30 条，
单行、BTTR 词表内、6–35 token。

照片按 `1.png`…`210.png` 编号采集，实际压缩包中 PNG/JPG 混合。导入时：

- 校验编号 1–210 各恰好一张；
- EXIF 方向校正，透明通道铺白底，统一保存为 canonical PNG；
- 不裁剪、不统一缩放、不做全局二值化；
- 计算 SHA-256、pixel SHA-256、pHash 和结构 tags。

| 项目 | 值 |
| --- | --- |
| 独立 data root | `data/photo_test/testonly_210/data_root/` |
| manifest | 210 行，`photo_test_210_0001`…`_0210` |
| manifest SHA-256 | `ea48768c0edd10e0294bd5f7c7e3f913e739b7ae098004fe8550506bcacd05c4` |
| fingerprint SHA-256 | `8baea0404bd0b69e7bbd29d8e1bbfa23d8d526989b3d624348fec355ef9fceda` |
| 成员 | member1–member7，各 30 |
| 类别 | 7 类，各 30 |
| token 长度 | 6–35，均值 17.35，中位数 16.5 |
| 图片尺寸 | 83×50 至 2188×887；中位 469×162 |
| 图像内容重复 | 210 内无重复；与原 490 条无重复 |
| 标签重叠 | 与原 490、adapter train/val/dev、repo train/val 均为 0 |
| 原 490 manifest | 未改动，SHA-256 仍为 `84861f98…f5f1d8` |

审计证据：[photo_test_210_import.json](../../reports/phase5/photo_test_210_import.json)、
[photo_test_210_visual_qa.json](../../reports/phase5/photo_test_210_visual_qa.json)。

视觉 QA 发现 `photo_test_210_0112` 的 gold 为
`\lim_{\gamma\to\infty}w=0`，但照片下标更像 `r`；三个模型也都输出 `r`。这是
数据质量观察，不修改冻结样本；最多影响 1/210（0.48 pp）。若剔除该样本，
M1/M2/M3 分别为 17.70%/60.29%/73.68%，排序和结论不变。

## 3. 冻结输入处理

| 模型 | 配置 | 输入处理 |
| --- | --- | --- |
| M1 BTTR | `configs/bttr_photo.yaml` | `binarize: always`：背景归一化 → Otsu → 黑底白字 → `max_width=450` |
| M2 Qwen 零样本 | `configs/vlm_zero.yaml` | RGB 原图；processor 65,536–262,144 像素预算；不二值化 |
| M3 Qwen LoRA | `configs/vlm_lora.yaml` | 同 M2；不二值化 |

三个模型使用与 E2 相同的冻结配置、prompt、decode 和 artifact；E2-B 没有单独的
调参过程。M2/M3 使用同一 Qwen3-VL-4B revision 和 P6 prompt，M3 使用同伴外部
LoRA adapter。M1 使用本仓库 Phase 2 checkpoint 和照片 profile。Qwen 图像预算
对 E2-B 的大图同样生效，没有针对该测试集修改。

## 4. 主结果

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | **17.62%** | 0.00% | 47.13% | 42.95% | 84.76% | 15.24% | 2,626.5 | 4,602.1 |
| M2 Qwen 零样本 | **60.00%** | 9.52% | 8.37% | 8.47% | 100.00% | 0.00% | 982.4 | 1,767.7 |
| M3 Qwen LoRA | **73.33%** | 73.33% | 5.24% | 5.94% | 100.00% | 0.00% | 1,351.4 | 2,339.8 |

关键观察：

1. **排序仍是 M3 > M2 > M1**：73.33% > 60.00% > 17.62%。
2. **M3 在训练公式不相交的 210 条上仍有明显优势**：相对 M2 +13.33 pp，
   writer-cluster 95% CI [10.00, 16.19]；相对 M1 +55.71 pp，[48.10, 63.81]。
3. **M2 相对 M1 +42.38 pp**，writer-cluster CI [34.29, 51.43]。
4. **M2 的严格指标仍被格式压低**：strict Norm-EM 60.00%，format 诊断 72.38%；
   26 条错误仅由 `\left/\right`、`\,` 等格式造成。M3 的格式差只有 2.38 pp。
5. **M1 不是“差一点”**：32 条 invalid（31 条 `UNBALANCED_BRACES`、1 条
   `RENDER_SYNTAX`），failure 15.24%，错误中位编辑距离 7。
6. **时延受共享 GPU 影响**：p50/p95 只描述本次共享卡运行，不是模型本身速度结论。

## 5. 与 E1 / E2 的比较

| 模型 | E1 官方 test 合并 | E2 490 条实拍 | E2-B 210 条训练不相交 | E2-B − E1 | E2-B − E2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 28.57% | 16.73% | **17.62%** | −10.95 pp | +0.89 pp |
| M2 Qwen 零样本 | 52.31% | 62.45% | **60.00%** | +7.69 pp | −2.45 pp |
| M3 Qwen LoRA | 62.15% | 83.67% | **73.33%** | +11.18 pp | **−10.34 pp** |

解释：

- E2 的 490 条公式全部来自官方 train，且 459/490（93.67%）的标签出现在 adapter
  train 中；E2-B 的 210 条公式与 adapter/repo 训练池标签重叠为 **0**。
- M3 从 E2 的 83.67% 降到 E2-B 的 73.33%（−10.34 pp），说明 E2 的绝对值和
  “M3 大幅领先”的幅度有一部分来自公式熟悉度/数据构成；不能把 83.67% 当作
  未见公式泛化。
- 但 M3 在 E2-B 仍高于 M2 13.33 pp，且 CI 不含 0；因此不能把 E2 的高分全部
  归因于“背答案”——LoRA 在训练公式不相交的照片上仍有可测增益。
- M2 从 62.45% 到 60.00%（−2.45 pp），基本稳定；M1 从 16.73% 到 17.62%
  （+0.89 pp），差异远小于 VLM。
- E1 与 E2-B 共享官方 test 的公式标签分布，但图像域不同；E2-B 不是 E1 的
  独立公式集，不能替代官方 test。E2 的 31 条 adapter-unseen 子集（M3 80.65%、
  M2 74.19%）样本太小，不能与 E2-B 的 210 条直接等价。

## 6. 分组结果

### 6.1 按成员（Norm-EM）

| 成员 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| member1 | 30 | 0.00% | 63.33% | 73.33% |
| member2 | 30 | 10.00% | 40.00% | 56.67% |
| member3 | 30 | 20.00% | 60.00% | 66.67% |
| member4 | 30 | 30.00% | 60.00% | 73.33% |
| member5 | 30 | 16.67% | 66.67% | 83.33% |
| member6 | 30 | 6.67% | 56.67% | 66.67% |
| member7 | 30 | 40.00% | 73.33% | 93.33% |

M3 的成员范围为 56.67%–93.33%，M2 为 40.00%–73.33%，M1 为 0.00%–40.00%。
member2 是 VLM 的最低点，member7 是最高点。每个成员拿到的是不同 30 条公式，
因此成员差异同时包含书写者和公式难度，不能当作纯 writer 效应。

### 6.2 按公式类别（Norm-EM）

| 类别 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| 分式与分式运算 | 30 | 30.00% | 70.00% | 90.00% |
| 根式与幂 | 30 | 16.67% | 66.67% | 73.33% |
| 上下标与求和/积分 | 30 | 10.00% | 53.33% | 76.67% |
| 上标与指数 | 30 | 6.67% | 70.00% | 83.33% |
| 下标与基础方程 | 30 | 20.00% | 56.67% | 63.33% |
| 复杂嵌套 | 30 | 13.33% | 36.67% | 60.00% |
| 基础表达式与不等式 | 30 | 26.67% | 66.67% | 66.67% |

M3 最低的是“复杂嵌套”60.00%、“下标与基础方程”63.33%、“基础表达式与不等式”
66.67%；最高的是“分式与分式运算”90.00%。M2 最低同样是“复杂嵌套”36.67%，
其次是“上下标与求和/积分”53.33%、“下标与基础方程”56.67%。每个类别只有 30 条，
区间较宽，不能把小类别排序外推。

### 6.3 按结构标签（Norm-EM）

| 标签 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| fraction | 62 | 20.97% | 59.68% | 80.65% |
| integral_sum | 32 | 9.38% | 53.12% | 78.12% |
| nested | 30 | 13.33% | 36.67% | 60.00% |
| plain | 30 | 26.67% | 66.67% | 66.67% |
| root | 45 | 15.56% | 57.78% | 62.22% |
| subscript | 77 | 15.58% | 50.65% | 67.53% |
| superscript | 72 | 11.11% | 62.50% | 73.61% |

与 E2 一致，嵌套、下标/上标和根式仍是主要难点；M3 的 fraction 最高（80.65%），
nested 最低（60.00%）。

### 6.4 按 token 长度（Norm-EM）

| 长度 | n | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| <10 | 48 | 22.92% | 58.33% | 66.67% |
| 10–14 | 45 | 26.67% | 55.56% | 77.78% |
| 15–19 | 33 | 15.15% | 69.70% | 63.64% |
| 20–29 | 66 | 13.64% | 65.15% | 81.82% |
| 30+ | 18 | 0.00% | 38.89% | 66.67% |

M3 没有单调的长度退化；30+ 只有 18 条，且与公式结构强相关，不能据此得出
“长公式更容易/更难”的稳定结论。M1 在 30+ 为 0%（18 条），与 E2 的长公式趋势一致。

## 7. 错误分析

### 7.1 错误规模与格式诊断

| 模型 | Norm-EM | structural 诊断 | format 诊断 | 仅格式错误 | 错误数 | 错误编辑中位数 | ≤1 edit | ≤2 edits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 17.62% | 18.10% | 18.10% | 1 | 173 | 7.0 | 15 | 30 |
| M2 零样本 | 60.00% | 68.57% | 72.38% | 26 | 84 | 3.0 | 21 | 41 |
| M3 LoRA | 73.33% | 75.24% | 75.71% | 5 | 56 | 2.0 | 18 | 30 |

`structural` 去掉 `\left/\right` 和单 token 花括号；`format` 另外去掉
`\limits`、`\,` 等间距控制。两者都是描述性诊断，不是官方等价性，不能写进主表。
M2 的格式伪失败明显多于 M3；M3 的错误更接近真实符号/结构替换。

### 7.2 模型互补性

| 对比 | 都对 | 仅前者对 | 仅后者对 | 都错 |
| --- | ---: | ---: | ---: | ---: |
| BTTR vs 零样本 | 27 | 10 | 99 | 74 |
| BTTR vs LoRA | 30 | 7 | 124 | 49 |
| 零样本 vs LoRA | 112 | 14 | 42 | 42 |

三个模型都对 25 条；至少一个模型对 173 条。LoRA 单独修复了 42 条零样本错误，
零样本单独修复 14 条；M3 的独有正确 37 条，M2 独有 12 条，M1 独有 5 条。
BTTR 相对两个 VLM 的互补价值很小。

### 7.3 代表性错误

| 模型 | 样本 | Gold | 预测 | 说明 |
| --- | --- | --- | --- | --- |
| M1 | 0001 | `[ab]=\frac{1}{2}(ab-ba)` | `[ab]=\frac{1}{2}(2t-b2)` | 结构接近但符号错 |
| M1 | 0002 | `c=\frac{b-1}{b+1}` | `\theta=\frac{b\cos f}{b+f}` | 公式整体误读 |
| M2 | 0004 | `\frac{1}{x}x=1` | `\frac{1}{x}=1` | 漏写末尾 x |
| M2 | 0034 | `\frac{(n-1)(n+2)}{n(k+n)}+\frac{2}{nk}` | `\frac{(n-1)(n-2)}{n(k+n)}+\frac{2}{nk}` | n+2→n−2 |
| M3 | 0024 | `s=-1-\sqrt{1-\frac{\alpha^{2}}{4}}` | `s=-1-\sqrt{1-\frac{x^{2}}{4}}` | α→x |
| M3 | 0028 | `\cos(x+y)-\cos x\cos y-\sin x\sin y` | `\cos(x+y)=\cos x\cos y-\sin x\sin y` | 减号→等号 |
| M3 | 0032 | `-\frac{1}{8}c^{3}` | `-\frac{1}{8}C^{3}` | c/C 大小写 |
| M3 | 0112 | `\lim_{\gamma\to\infty}w=0` | `\lim_{r\to\infty}w=0` | 疑似照片写成 r，gold 为 γ |

M2 的高频替换（描述性统计，来自 84 条错误）：

```text
X→x (8)   \rightarrow→\to (4)   p→P (4)   o→0 (4)
b→6 (3)   x→\chi (3)   \sigma→\theta (3)   }→\, (3)
p→0 (3)   c→C (3)
```

M3 的高频替换（来自 56 条错误）：

```text
x→X (8)   c→C (5)   \gamma→r (5)   C→c (4)
\sigma→b (3)   \sigma→\alpha (2)   p→P (2)   P→p (2)
```

这些统计不是严格的错误类型分类，只用于说明剩余误差集中在大小写、近形符号、
希腊字母和少数运算符。

### 7.4 与 E2 错误结构的关系

E2 的 M3 错误 80 条、42 条只差 1 个 token；E2-B 的 M3 错误 56 条、18 条只差
1 个 token，比例相近。主要差异不是错误“类型”突然改变，而是 E2-B 的训练公式
不相交使结构/符号错误更多，M3 从 83.67% 降到 73.33%。这支持“公式熟悉度贡献
了 E2 的一部分高分”，但不能解释全部差距。

## 8. 有效性边界

1. E2-B 只有 210 条，7 位 writer、7 类各 30 条；分组结果的不确定性明显大于
   E1/E2 主表，不能把单个类别或单个 writer 的差值当作稳定结论。
2. 公式来自官方 test 标签，与 adapter/repo 训练池标签不相交；但照片是成员
   摆拍的单行、BTTR 词表内公式，不是任意真实场景，也不含矩阵/多行。
3. E2-B 与 E1 共享官方 test 的公式标签分布，因此不能声称“与 E1 完全独立”；
   它能回答的是“训练公式不相交的实拍识别”，不是新的官方 test 榜单。
4. 照片导入只做 EXIF/RGB/canonical PNG；没有用模型输出反向筛选或修补样本。
5. 单 seed、单次评测；p50/p95 受共享 GPU 0 上其他用户 vLLM 的影响，不作为
   模型本身速度结论。
6. 视觉 QA 发现 1 条疑似 gold/照片不一致（`_0112`），保留在分母中；不因
   模型答错而剔除。剔除敏感性分析见 §2。
7. E2-B 只计算 Norm-EM 及格式诊断；没有对该测试集单独计算官方 SymLG
   ExpRate。官方 SymLG 结果仍只属于 E1（gold-LaTeX 口径），不能与 E2-B 混表。

## 9. 结论

1. **在 210 条训练公式不相交的实拍上，M3 LoRA 仍最好（73.33%），M2 零样本次之
   （60.00%），M1 BTTR 最差（17.62%）**；三者排序与 E1/E2 一致。
2. **E2 的 83.67% 是乐观的**：换到训练公式不相交的 E2-B 后 M3 下降 10.34 pp；
   但 M3 仍比 M2 高 13.33 pp（writer-cluster CI [10.00,16.19]），说明 LoRA 的
   增益不只是“见过公式”。
3. **零样本的主要剩余损失仍是格式**：strict 60.00%，format 诊断 72.38%，26 条
   错误仅由格式造成；M3 的格式伪失败只有 5 条。
4. **BTTR 仍不适合真实照片**：17.62%，15.24% failure，32 条 invalid，错误中位
   编辑距离 7；二值化没有消除手写/拍摄域偏移。
5. **复杂嵌套、下标/上标、根式是共同弱点**；M3 的 nested 只有 60.00%、root
   62.22%、subscript 67.53%。这些分组样本各只有 30–77 条，不能过度解读。
6. **E2-B 支持更谨慎的泛化表述**：在本课程冻结协议和这批 210 张干净单行照片上，
   LoRA VLM 优于零样本和 BTTR；但不能外推到任意真实场景、矩阵/多行或官方榜单。

## 10. 证据索引

```text
data/photo_test/testonly_210/formulas.json
data/photo_test/testonly_210/data_root/manifests/photo_test.jsonl
data/photo_test/testonly_210/data_root/photo_test/fingerprint.json
data/photo_test/testonly_210/data_root/processed/images/photo_test/
results/runs/phase5-e2b-bttr-photo_test_210/
results/runs/phase5-e2b-qwen3vl_zero-photo_test_210/
results/runs/phase5-e2b-qwen3vl_lora-photo_test_210/
results/summary/e2b_photo_test_210_results.json
results/summary/e2b_photo_test_210_results.csv
reports/phase5/e2b_error_cases.csv
reports/phase5/e2b_completeness.json
reports/phase5/e2b_analysis.log
reports/phase5/photo_test_210_import.json
reports/phase5/photo_test_210_visual_qa.json
reports/phase5/photo_test_210_contact_1.png … _6.png
scripts/import_photo_test_210.py
scripts/run_phase5_e2b.sh
scripts/analyze_e2b_photo_test.py
scripts/check_e2b_photo_test.py
```
