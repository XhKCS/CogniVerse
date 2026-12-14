# Phase 5 实验发现（E1/E2/E2-B/E3/E5）

日期 2026-12-08（2026-12-14 更新 E1 官方 SymLG、E2/E2-B/E3/E5 状态）。范围：M1/M2/M3 在 CROHME test2014/2016/2019 的完整冻结评测。Norm-EM 数字来自 `results/runs/phase5-e1-*/scored/metrics.json`；官方 SymLG 数字来自 `results/summary/structural_exp_rate.json`（gold-LaTeX 口径）；没有使用论文数值、mock 或同伴报告数字替代本仓库运行。E2 `photo_test` 已完成 490 条实拍评测（主表 M1 16.73%、M2 62.45%、M3 83.67%；seed7 附录 6.33%）；E2-B 210 条训练公式不相交实拍已完成（M1 17.62%、M2 60.00%、M3 73.33%）；E5 合成退化已完成（test2019 200 条 × 7 条件，见 `docs/report/e5_degradation_results.md`）；E3 自动分组与 reviewer1 单人复核 104/104 已完成（`e3_failure_review.md`），第二 reviewer/双人仲裁待补。

## 0. 指标速查

完整定义、公式和例子见 [指标说明](metrics.md)。

| 指标 | 中文含义 | 方向 | 备注 |
| --- | --- | --- | --- |
| **Norm-EM** | 规范化精确匹配：去掉 `$`、空白、`\dfrac` 等格式差异后，预测 LaTeX token 与真值完全一致的比例 | 越高越好 | **主指标**；失败计入分母并算错 |
| **Raw EM** | 原始精确匹配：模型原始字符串与 gold 字符串逐字符完全相同 | 越高越好 | 对 `$...$`/空格敏感；主要看格式合规 |
| **SER** | 符号错误率：token 编辑距离总和 / gold token 总数 | 越低越好 | 部分正确诊断；长公式权重大 |
| **NED** | 归一化编辑距离：逐样本编辑距离 / 较长序列长度，再平均 | 越低越好 | 每样本等权；0 为完美 |
| **Render rate** | KaTeX 可渲染的非空预测比例 | 越高越好 | 不是准确率 |
| **Failure rate** | status 非 `ok` 的比例（invalid/timeout/error/TRUNCATED） | 越低越好 | 失败不从分母删除 |
| **p50 / p95** | 单样本推理时延的中位数 / 95 分位 | 越低越好 | 单卡 batch=1，不含 Web 网络 |
| **SymLG ExpRate** | 官方符号标签图（符号节点 + 空间关系边）与 gold 完全一致的比例 | 越高越好 | 官方 `tex2symlg` + LgEval；gold-LaTeX 口径，见 [官方 SymLG 结构 ExpRate](structural_exp_rate.md) |

一句话：**主表看 Norm-EM；Raw EM 看格式；SER/NED 看部分正确；Render/Failure 看输出合法性；p50/p95 看成本；SymLG ExpRate 单独作为官方结构口径。**

## 1. 协议

| 项目 | 值 |
| --- | --- |
| 数据 | 官方 test2014 986 / test2016 1,147 / test2019 1,199，共 3,332 |
| 指标 | 项目 `latex-v2-strict`（层 A 严格别名）Norm-EM 为主；Raw EM、SER、NED、render、failure 为辅；v1 评分保留在 `scored-v1/` |
| 模型 | M1 `bttr`；M2 `qwen3vl_zero` P6；M3 `qwen3vl_lora` 同伴 adapter |
| 解码 | BTTR beam10/200/alpha1.0；Qwen greedy、max_new_tokens 256、BF16/SDPA |
| 图像 | 官方 canonical PNG；BTTR 走 legacy 反转；Qwen `image_min_pixels=65536` |
| 运行 | 单卡 GPU 0、batch=1、warmup=1；每个 run 完整 split |
| 证据 | `results/runs/phase5-e1-*/`；汇总 `results/summary/main_results.json` |

配置在 E1 启动前冻结；没有根据 test 结果调 prompt、阈值、预处理或 decode。

## 2. 主结果

| 模型 | test2014 | test2016 | test2019 | 合并 Norm-EM |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 28.95% | 24.35% | **28.57%** |
| M2 Qwen 零样本 | 56.39% | 50.13% | 51.04% | **52.31%** |
| M3 Qwen LoRA | 66.53% | 59.81% | 60.80% | **62.15%** |

配对 bootstrap（2,000 次，按 sample_id，95% CI）：

| 对比 | 差值 | 95% CI |
| --- | ---: | --- |
| M2 − M1 | +23.74 pp | [21.94, 25.60] |
| M3 − M1 | +33.58 pp | [31.75, 35.47] |
| M3 − M2 | +9.84 pp | [8.40, 11.44] |

三个 split 的排序一致：M3 > M2 > M1。

官方 SymLG 结构 ExpRate（gold-LaTeX 口径；完整方法和覆盖率见
[官方 SymLG 结构 ExpRate](structural_exp_rate.md)）：

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 29.61% | 25.15% | **29.09%** |
| M2 Qwen 零样本 | 64.60% | 58.25% | 59.31% | **60.52%** |
| M3 Qwen LoRA | 66.73% | 61.92% | 63.16% | **63.79%** |

官方 SymLG 与 Norm-EM 是两个口径：SymLG 比较符号图，能接受部分花括号/空格差异。
在本数据中，9 个 model/split 的“仅 Norm-EM”均为 0，即所有 Norm-EM 正确的样本
也都 SymLG 正确；官方率高于 Norm-EM 的部分全部是“写法不同但符号图相同”的样本。
M2 合并 60.52% 比 Norm-EM 52.31% 高 8.21 pp，主要来自 Qwen 的 `q_t` vs `q_{t}`、
`$...$`、`\left...\right`、`\ ` 等格式写法；M3 高 1.64 pp、M1 高 0.52 pp。
不能把这些差值解释为符号识别能力提升。test2016/test2019 各有 2 条 gold caption
无法转换，官方分母为 1,145/1,197。

## 3. 效率与失败

| 模型 | Raw EM | SER | NED | Render | Failure | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 | 28.57% | 27.05% | 26.61% | 92.95% | 7.05% | 212–308 ms | 418–612 ms |
| M2 | 5.04% | 11.97% | 11.22% | 99.61% | 0.36% | 525–678 ms | 1566–2023 ms |
| M3 | 0.12% | 8.71% | 8.03% | 99.88% | 0.09% | 883–1184 ms | 2334–3091 ms |

- M1 的 Raw EM 与 Norm-EM 相同，因为 BTTR 输出通常没有外层包装；M2/M3 的 Raw EM
  很低，主要来自 `$...$`、空格和格式差异，规范化后差距缩小。报告主指标使用 Norm-EM。
- M1 的 failure 7.05%，显著高于两个 Qwen 模型；包含不可渲染/截断输出。
- M3 精度最高但 p50 最慢，约 0.9–1.2 s/图；M2 约 0.5–0.7 s；M1 约 0.2–0.3 s。
  这是单卡 batch=1 的串行推理时延，不是 Web 网络延迟。

## 4. 解释与限制

1. **M3 是同伴 adapter，不是本仓库训练。** 官方 test 未参与其训练，所以 E1 可用；
   但本仓库 val884 中 827/884 在它的训练池，不能用 val884 评价它。E4 25% 实验
   因此 `BLOCKED`。报告必须写明 provenance。
2. **M1 在官方 test 上低于同伴 seed7。** 用 canonical 图像配置
   `configs/bttr_seed7_eval.yaml` 复跑 seed7（E1-AUX）得到
   33.27/31.82/29.61，合并 **31.45%**，与我方 M1 的
   33.27/28.95/24.35（合并 28.57%）相比，seed7 在 test2016/2019 更高。
   这排除了 runner 与 partner 二值化预处理差异；差异可能来自训练数据量
   （seed7 8,192 vs 我方 7,951）、epoch/有效 batch、随机划分与选模，
   不能据此断言我方训练有 bug。seed7 只放附录，不替换 M1 主表。
3. **不能把 E1 的 62.15% 与 P6 val 的 54.52% 直接比较**：split 不同，M3 也不是
   用本仓库 val 选出的。val 只用于描述当前 P6 零样本；主表以官方 test 为准。
4. **单 seed、单次评测。** bootstrap CI 只反映样本抽样不确定性，不覆盖训练 seed
   方差；不宣称统计上的 SOTA 或普遍优越。
5. **官方结构指标已补 E1。** 使用缓存中的官方 `tex2symlg` + LgEval 对冻结预测
   做了全量 SymLG 评测；gold 是官方 caption LaTeX（BTTR 数据包没有 InkML/LG），
   因此口径为 gold-LaTeX SymLG，不是 InkML 派生真值图。E2/E5 仍只报告 Norm-EM。
   结果见 [官方 SymLG 结构 ExpRate](structural_exp_rate.md)。
6. **photo_test 已完成评测。** 490 张实拍照片已冻结；主表 M1 16.73%、M2 62.45%、M3 83.67%，seed7 附录 6.33%。详见下节与 [E2 结果报告](e2_photo_test_results.md)；不能用同伴 4 张调试图替代。

## 4.1 E1-AUX：seed7 附录对照

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 我方 BTTR | 33.27% | 28.95% | 24.35% | 28.57% |
| AUX seed7（离线 config） | 33.27% | 31.82% | 29.61% | **31.45%** |

seed7 在 test2014 与 M1 持平，在 test2016/2019 更高；它的 render 91.18%、
failure 8.82%，更接近 M1 的失败水平。该表只用于附录解释训练 recipe 差异，
不进入 M1/M2/M3 主表。

## 4.2 训练集是否包含矩阵/多行

检查 7,951 条训练 manifest：

| 检查 | 数量 |
| --- | ---: |
| `matrix` 结构标签 | 0 |
| 标签含 `\begin` | 0 |
| 标签含 `cases` | 0 |
| 标签含 `\\` / `\cr` | 0 |

BTTR 词表也没有 `\begin`、`\end`、`matrix`、`cases` 等 token。因此 BTTR 是
**单行公式**模型，训练分布不包含矩阵/多行结构。

结论：主 490 条 photo_test **不包含**矩阵/多行；它们只放在可选的
[多行诊断附录](../photo_test_multiline_diagnostic.md)，单独报告、不混入主 Norm-EM。
如果把多行公式放进主测试，BTTR 会因词表/训练分布直接失败，测到的是架构边界，
不是公平的识别能力对比。

## 4.3 失败归因

逐样本失败归因见 [E1 失败分析](failure_analysis.md)。重灾区为 integral_sum、
subscript、nested、长公式、上下标附着、大小写/Greek 近形符号。当前官方 v2（层 A）
为 M2 52.31%、M3 62.15%；层 B 额外解释 M2 195 个、M3 37 个失败，诊断值
M2 58.16%、M3 63.27%。`\le` 是 ≤，不是严格小于；`\ldots`/`\cdots` 不同，
不能合并。
**不能用官方 test 失败调 prompt；候选优化必须先在 val884 选择，再到新的冻结 test
或 E2 验证。**

## 5. 结论

在冻结的官方 test 协议下，同一 Qwen3-VL-4B base 的 LoRA adapter（M3）明显优于
零样本（M2），两者都明显优于 BTTR（M1）；M1 的域内/官方 test 精度与效率 trade-off
清楚：BTTR 最快但准确率最低，LoRA 最慢但准确率最高。该结论只覆盖 CROHME 官方
test；真实照片由 E2 单独回答，见下节。

## E2：photo_test 实拍结果（2026-12-12）

E2 主实验已在冻结的 490 条 `photo_test` 上完成，每个模型 490/490 条；
M1 使用 `configs/bttr_photo.yaml`（`binarize: always`, `max_width=450`），
M2/M3 使用 RGB 原图、不做二值化。seed7 因会话中断在 295/490 处恢复，
完成后作为 E2-AUX 附录补入：**6.33%**，33.06% failure，主要受同伴预处理
未对 2–3 宽高比大图做缩放影响；不进入主表。

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 16.73% | 0.00% | 48.93% | 42.81% | 85.10% | 15.10% |
| M2 Qwen 零样本 | 62.45% | 8.78% | 6.44% | 7.03% | 99.80% | 0.20% |
| M3 Qwen LoRA | 83.67% | 83.67% | 2.15% | 2.39% | 100.00% | 0.00% |
| AUX BTTR seed7 | 6.33% | 0.00% | 126.96% | 62.46% | 68.57% | 33.06% |

完整分组、错误分析、有效性和后续事项见
[E2 结果报告](e2_photo_test_results.md)、
`results/summary/e2_photo_test_results.json` 与 `reports/phase5/e2_error_cases.csv`。
photo_test 的 490 条公式全部取自官方 train（459/490 标签出现在同伴 adapter
训练 manifest），因此 83.67% 不能当作完全公式无关的泛化结果；E2 也不能替代
E1 的官方 test 主表。

## E2-B：210 条训练公式不相交实拍（2026-12-14）

E2-B 的 210 条公式来自官方 test2014/2016/2019 标签，排除 adapter train/val/dev、
本仓库 train/val 和原 490 条 photo_test 的标签；与训练池标签重叠 **0/210**。
照片 7 人 ×30，导入独立 data root，原 490 条冻结产物不变。三模型串行在共享
GPU 0 上完成；最终 Norm-EM：

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 17.62% | 0.00% | 47.13% | 42.95% | 84.76% | 15.24% |
| M2 Qwen 零样本 | 60.00% | 9.52% | 8.37% | 8.47% | 100.00% | 0.00% |
| M3 Qwen LoRA | 73.33% | 73.33% | 5.24% | 5.94% | 100.00% | 0.00% |

writer-cluster bootstrap：M3−M2 +13.33 pp [10.00,16.19]。M3 比 E2 490 的
83.67% 低 **10.34 pp**，说明 E2 的高分有一部分来自公式熟悉度；但 M3 仍显著
高于 M2，LoRA 的增益不全是“背答案”。完整数据/分组/错误分析见
[E2-B 报告](e2b_photo_test_210_results.md)。注意：E2-B 与 E1 共享官方 test
的公式标签分布，不能声称与 E1 完全独立；且 `photo_test_210_0112` 有 1 条
疑似照片/gold 不一致，保留不修改。

## E5：合成退化鲁棒性（2026-12-12/13）

从冻结的 `test2019` 按主结构分层抽 200 条（integral_sum 23、root 32、fraction 39、
superscript 35、subscript 18、plain 53），每条形变 6 个退化条件 + clean；三个模型
各 200 条/条件。变换参数在 val 校准后冻结；200 条公式与 adapter train 的精确标签
重叠 **0/200**。每个模型 1,400 条预测（三模型共 4,200 条）是重复测量；统计单位是 200 条源公式，所有区间按 sample_id 配对 bootstrap。

| 条件 | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: |
| clean | 25.50% | 54.00% | 65.50% |
| blur-light | 21.50% | 57.00% | 65.00% |
| blur-heavy | **3.50%** | 56.50% | 66.00% |
| rotate-light | 26.00% | 55.00% | 66.50% |
| rotate-heavy | 25.00% | 54.00% | 68.00% |
| illumination-light | 25.00% | 55.50% | 67.00% |
| illumination-heavy | **6.50%** | 53.00% | 64.00% |

- M1 只有 blur-heavy（−22.0 pp，95% CI [−28.0,−16.5]）和 illumination-heavy
  （−19.0 pp，[−25.0,−13.5]）显著下降；51 条 clean-correct 中分别丢掉 44 条和 39 条。
  旋转/轻退化净变化在 ±0.5 pp 内。
- M2 所有条件 Δ 为 −1.0 到 +3.0 pp，M3 为 −1.5 到 +2.5 pp，所有配对 CI 含 0；
  M3 仍是全部条件绝对值最高。
- 重退化下 M1 的 subscript/root/fraction 平均损伤 −30.6/−26.6/−24.4 pp；
  M3 只有 subscript −8.3 pp 较明显，M2 fraction −5.1 pp。
- 失败：M1 4.0%–7.5%（几乎全是 `UNBALANCED_BRACES`），M2 仅 clean 1 条 truncation，
  M3 仅 2 条 failure。
- 不能把 E5 外推到真实照片/任意退化；M1 使用 E1 的 legacy 反色，重亮度下降包含
  预处理因素。完整报告：[e5_degradation_results.md](e5_degradation_results.md)。

## E3：结构/长度分组与失败复核（2026-12-13）

E3 复用 E1/E2 冻结预测，不重新推理。结构按 gold 多标签；长度主表用 train
7,951 条的 tertile（短 ≤8、中 9–19、长 ≥20），旧绝对分组保留在 CSV。
完整表、图和复核包见 [e3_failure_review.md](e3_failure_review.md)。

**E1（3,332 条/模型）**：

| 结构 | N | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| integral_sum | 369 | 15.72% | 30.08% | 46.61% |
| subscript | 960 | 17.50% | 35.21% | 48.23% |
| nested | 571 | 14.89% | 39.40% | 50.61% |
| plain | 888 | 37.05% | 69.59% | 73.76% |

| 长度 | N | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| short（≤8） | 1,001 | 46.05% | 63.44% | 69.03% |
| medium（9–19） | 1,224 | 31.86% | 55.80% | 65.52% |
| long（≥20） | 1,107 | 9.12% | 38.39% | 52.21% |

**E2（490 条/模型）**：M3 在 7 个 writer 上为 75.7%–95.7%，M2 为 45.7%–74.3%，
M1 为 4.3%–28.6%；integral_sum 的 M3/M2/M1 为 71.43%/42.86%/11.69%。
E1 中两个 VLM 都错、M1 对的样本只有 96 条，两个 VLM 都错共 1,055 条；M1 的局部
优势不足以改变总体排序。

自动错误分类覆盖全部 6,361 条错误（E1 5,230、E2 1,131），多标签统计
substitution/missing/extra/structure/invalid。固定 seed 20261213 抽取 104 条：
E1 30、E2 40（含 seed7）、跨模型 20、E2 正确 QA 14；104 不是 104 条错误。

reviewer1 已完成 **104/104 单人复核**。70 条错误样本的人工标签（多标签）：

| 模型 | N | substitution | structure | extra | missing | invalid | other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 20 | 17 | 14 | 11 | 10 | 4 | 0 |
| M2 零样本 | 20 | 13 | 4 | 5 | 8 | 0 | 1 |
| M3 LoRA | 20 | 18 | 4 | 3 | 3 | 0 | 0 |
| AUX seed7 | 10 | 10 | 8 | 8 | 1 | 6 | 0 |
| **合计** | **70** | **58** | **30** | **27** | **22** | **10** | **1** |

自动/人工完全一致 55/70（78.6%）；特殊标记：上下标 27 candidate/2 confirmed，
分母范围 11 candidate/2 confirmed；没有“擅自化简/纠正”confirmed。5 条 M2 样本
被人工判为仅花括号/布局差异（`e3-0045/0050/0096/0099/0101`），提示严格 Norm-EM
对 M2 有格式低估，但 5/70 是抽样描述。E2 的 54 条抽样图像均未见 data issue。

**复核状态**：`human_single_reviewer_completed`，reviewer1 104/104，`two_person_reviewed=false`，第二 reviewer `pending`；未做 Cohen's kappa。E3 自动分组与单人复核完成，但不能写成“双人人工复核完成”。
