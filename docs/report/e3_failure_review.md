# E3：结构/长度分组与失败案例复核

> 日期：2026-12-13  
> 范围：E1 官方 test（3,332 条/模型）与 E2 photo_test（490 条/模型）的冻结预测  
> 状态：**自动分组完成；reviewer1 单人复核 104/104 完成；第二 reviewer/双人仲裁待补**

## 1. 目的与边界

E3 不重新训练、不重新推理，也不修改任何预测或主表指标。它只做两件事：

1. 用 **gold 的结构标签和长度** 对冻结预测分组，定位三模型的重灾区；
2. 从冻结错误中按固定 seed 抽取样本，做一次 **reviewer1 单人复核**（104/104），区分模型错误与数据问题，并检查“擅自化简/纠正”、上下标附着、分母范围等特殊错误。

E3 的结果是**描述性**的，不能用来在 test 上选 prompt、阈值或预处理；E2 的公式与 adapter train 有重叠，也不能把 E3 的 E2 数字当作未见公式泛化。

## 2. 分组定义

- 结构标签来自 gold：`fraction`、`subscript`、`superscript`、`root`、`integral_sum`、`nested`、`matrix`、`plain`，允许多标签重叠；表内 N 不能相加当成总样本数。
- `nested` 定义为 gold token 最大花括号深度 ≥2；`matrix` 在当前 CROHME/photo_test 中 N=0，不强行补类别。
- 主结构表使用互斥优先级：`integral_sum > root > fraction > superscript > subscript > plain`。
- 长度主表用 **train 7,951 条的 tertile**：短 ≤8、中 9–19、长 ≥20。旧的绝对分组（`<10`、`10–14`、`15–19`、`20–29`、`30+`）保留在 CSV/附录，便于与既有报告衔接。
- 每个分组报告 N、Norm-EM、Raw EM、SER、NED、render rate、failure rate；小分组只做描述，不宣称显著性。

## 3. E1：官方 test 结构/长度

E1 三个 split 合并，N=3,332；同一公式可属于多个 tag。

### 3.1 结构标签（Norm-EM）

| 结构 | N | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| integral_sum | 369 | 15.72% | 30.08% | 46.61% |
| subscript | 960 | 17.50% | 35.21% | 48.23% |
| nested | 571 | 14.89% | 39.40% | 50.61% |
| superscript | 1,089 | 17.54% | 40.31% | 52.98% |
| fraction | 934 | 25.05% | 48.82% | 58.78% |
| root | 524 | 28.44% | 54.58% | 61.83% |
| plain | 888 | 37.05% | 69.59% | 73.76% |

![E1 结构标签](../../reports/phase5/e3_e1_structure.png)

### 3.2 互斥主结构（Norm-EM）

| 主结构 | N | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| integral_sum | 369 | 15.72% | 30.08% | 46.61% |
| root | 488 | 30.33% | 57.17% | 63.73% |
| fraction | 645 | 26.67% | 49.77% | 60.00% |
| superscript | 536 | 24.63% | 45.34% | 58.40% |
| subscript | 406 | 27.83% | 42.12% | 57.39% |
| plain | 888 | 37.05% | 69.59% | 73.76% |

### 3.3 train tertile 长度

| 长度 | N | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: | ---: |
| short（≤8） | 1,001 | 46.05% | 63.44% | 69.03% |
| medium（9–19） | 1,224 | 31.86% | 55.80% | 65.52% |
| long（≥20） | 1,107 | 9.12% | 38.39% | 52.21% |

![E1 长度分组](../../reports/phase5/e3_e1_length.png)

M1 从短到长下降 36.9 pp，M2 下降 25.1 pp，M3 下降 16.8 pp；长公式是三者共同难点，但 M3 的下降最平缓。旧的绝对分组（`<10` 到 `30+`）与上述趋势一致，见 `results/summary/e3_group_metrics.csv`。

## 4. E2：photo_test 结构/长度/成员

E2 每个模型 490 条；writer 每人 70 条。

### 4.1 结构标签（Norm-EM）

| 结构 | N | M1 BTTR | M2 零样本 | M3 LoRA | AUX seed7 |
| --- | ---: | ---: | ---: | ---: | ---: |
| integral_sum | 77 | 11.69% | 42.86% | 71.43% | 2.60% |
| subscript | 180 | 11.67% | 48.33% | 80.00% | 4.44% |
| nested | 70 | 10.00% | 64.29% | 81.43% | 5.71% |
| superscript | 211 | 11.85% | 57.82% | 79.15% | 3.32% |
| fraction | 132 | 15.91% | 66.67% | 84.85% | 6.82% |
| root | 107 | 16.82% | 59.81% | 84.11% | 5.61% |
| plain | 70 | 24.29% | 84.29% | 90.00% | 12.86% |

![E2 结构标签](../../reports/phase5/e3_e2_structure.png)

### 4.2 train tertile 长度

| 长度 | N | M1 BTTR | M2 零样本 | M3 LoRA | AUX seed7 |
| --- | ---: | ---: | ---: | ---: | ---: |
| short（≤8） | 86 | 18.60% | 60.47% | 82.56% | 13.95% |
| medium（9–19） | 245 | 20.41% | 62.86% | 84.90% | 6.12% |
| long（≥20） | 159 | 10.06% | 62.89% | 82.39% | 2.52% |

![E2 长度分组](../../reports/phase5/e3_e2_length.png)

E2 的长公式子集只有 159 条；M3 在 long 与 medium 接近，M2 也较平，不能把 E1 的“长公式硬伤”直接等价到 E2。

### 4.3 成员/writer

| writer | N | M1 BTTR | M2 零样本 | M3 LoRA | AUX seed7 |
| --- | ---: | ---: | ---: | ---: | ---: |
| member1 | 70 | 18.6% | 68.6% | 85.7% | 4.3% |
| member2 | 70 | 28.6% | 61.4% | 75.7% | 11.4% |
| member3 | 70 | 4.3% | 51.4% | 77.1% | 2.9% |
| member4 | 70 | 10.0% | 62.9% | 95.7% | 0.0% |
| member5 | 70 | 20.0% | 74.3% | 90.0% | 0.0% |
| member6 | 70 | 21.4% | 45.7% | 77.1% | 14.3% |
| member7 | 70 | 14.3% | 72.9% | 84.3% | 11.4% |

M3 的 writer 范围为 **75.7%–95.7%**，M2 为 **45.7%–74.3%**，M1 为 **4.3%–28.6%**。writer 间差异说明书写风格仍是实拍误差来源；seed7 在同一 writer 上为 0–14.3%，进一步说明其预处理/域适配问题大于模型差异。

### 4.4 类别（7 类，每类 70 条）

| 类别 | M1 BTTR | M2 零样本 | M3 LoRA | AUX seed7 |
| --- | ---: | ---: | ---: | ---: |
| 上下标与求和/积分 | 12.9% | 42.9% | 75.7% | 2.9% |
| 上标与指数 | 15.7% | 71.4% | 85.7% | 2.9% |
| 下标与基础方程 | 20.0% | 52.9% | 87.1% | 7.1% |
| 分式与分式运算 | 18.6% | 68.6% | 87.1% | 8.6% |
| 基础表达式与不等式 | 24.3% | 84.3% | 90.0% | 12.9% |
| 复杂嵌套 | 10.0% | 64.3% | 81.4% | 5.7% |
| 根式与幂 | 15.7% | 52.9% | 78.6% | 4.3% |

## 5. 自动错误分类与跨模型

对全部错误做机器可复现的自动标签（多标签，不冒充人工）：

| 语料/模型 | 错误数 | substitution | missing | extra | structure | invalid/truncated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 M1 | 2,380 | 1,829 | 1,259 | 819 | 1,121 | 235 |
| E1 M2 | 1,589 | 1,157 | 551 | 562 | 600 | 12 |
| E1 M3 | 1,261 | 992 | 356 | 340 | 369 | 3 |
| E2 M1 | 408 | 382 | 153 | 198 | 240 | 74 |
| E2 M2 | 184 | 105 | 82 | 47 | 75 | 1 |
| E2 M3 | 80 | 61 | 22 | 10 | 15 | 0 |
| E2 seed7 | 459 | 444 | 109 | 318 | 340 | 162 |

![E1 自动错误类型](../../reports/phase5/e3_error_types.png)

E1 同一 sample_id 的跨模型结果：

```text
both VLM correct          1,537
only M3 correct             534
only M2 correct             206
both VLM wrong            1,055
M1 correct & both VLM wrong  96
```

![E1 跨模型结果](../../reports/phase5/e3_cross_model.png)

**M1 的“优势区”确实存在但很小**：96 条两个 VLM 都错、BTTR 对；这不足以改变总体排序。VLM 的共同盲区仍是 1,055 条，集中在上下标、嵌套、分式/根式和求和/积分。

## 6. 单人复核（reviewer1 已完成）

### 6.1 抽样

固定 seed **20261213**，按结构/长度/writer 分层：

| 子集 | 数量 |
| --- | ---: |
| E1 每模型 10 条错误 | 30 |
| E2 每模型 10 条错误（含 seed7） | 40 |
| E1 跨模型案例（5 类 ×4） | 20 |
| E2 正确样本数据 QA（7 writer ×2） | 14 |
| **合计** | **104** |

**104 不是 104 条错误**：其中 70 条是单模型错误样本（E1 30 + E2 40，含 seed7），
20 条是 E1 跨模型对照（16 条至少一个模型答对、4 条三模型都错），14 条是 E2 正确
样本数据 QA（三模型都答对）。所以看到“某些模型回答正确”是设计使然，不是抽样错误。

复核表：`reports/phase5/e3_manual_review.csv`  
Web 复核导出：`reports/phase5/e3_manual_review_web.csv`（reviewer1，104/104 reviewed）  
复核包：`reports/phase5/e3_review_packet.html`  
E2 图像检查：`reports/phase5/e3_e2_error_sheet.png`、`e3_e2_qa_sheet.png`

### 6.2 人工标签（70 条错误样本）

reviewer1 对 70 条单模型错误样本的人工标签（多标签；N 为样本数）：

| 模型 | N | substitution | structure | extra | missing | invalid/truncated | other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 20 | 17 | 14 | 11 | 10 | 4 | 0 |
| M2 零样本 | 20 | 13 | 4 | 5 | 8 | 0 | 1 |
| M3 LoRA | 20 | 18 | 4 | 3 | 3 | 0 | 0 |
| AUX seed7 | 10 | 10 | 8 | 8 | 1 | 6 | 0 |
| **合计** | **70** | **58** | **30** | **27** | **22** | **10** | **1** |

- 自动标签与人工标签的**完全集合一致率**为 **55/70（78.6%）**；15 条有人工增删类别。
- 特殊标记：70 条错误样本中 **擅自化简/纠正均为未观察到**；上下标附着 **27 candidate / 2 confirmed**；分母/根式范围 **11 candidate / 2 confirmed**。
- 17 条有备注；6 条 E1 跨模型案例有备注，主要记录“哪个模型错、错在符号/大小写/漏写”。

**格式/花括号伪失败：** 5 条错误样本的备注明确写“只是漏掉/多写花括号，不能算错”，
全部来自 M2 零样本。这是严格 `latex-v2-strict` 把单 token 花括号/布局差异计入错误的结果，
和层 B 诊断方向一致；但这是分层抽样中的 5/70，不能当作全量伪失败率。

| review_id | Gold | Pred | 人工备注 |
| --- | --- | --- | --- |
| e3-0045 | `[x]{+}[y]{+}[z]` | `[x]+[y]+[z]` | 仅缺少花括号，不能算错 |
| e3-0050 | `F(x)=x(1+\frac{x}{a})` | `F(x)=x\left(1+\frac{x}{a}\right)` | 仅多写布局，不能算错 |
| e3-0096 | `f(x_{0})=Y` | `f(x_0)=Y` | 仅漏掉花括号，不能算错 |
| e3-0099 | `a_{n-1}a_{n}=a_{1}` | `a_{n-1}a_n=a_1` | 仅漏掉花括号，严格来说不能算错 |
| e3-0101 | `a_{n}=o(b_{n})` | `a_n=o(b_n)` | 仅漏掉花括号，严格来说不能算错 |

完整机器可读汇总：`results/summary/e3_review_results.json`。

### 6.3 E2 数据 QA（54/54 未见问题）

- 14 条正确样本：照片、编号、gold 均一致，**14/14 未见 data issue**。
- 40 条 E2 错误样本：图像与 gold 一致，**40/40 未见明显错拍/标签错配**。
- 合计 **54/54** 人工检查未见数据问题；但这只是抽样，不覆盖全部 490 条。
- 因此 E2 的主要差距仍应归因于模型/预处理/域偏移；不能声称“全库无数据错误”。

### 6.4 Web 操作

1. 打开 `http://127.0.0.1:8110/?view=e3`（需要本地或 SSH 转发；顶部也有“E3 复核”）。
2. 顶部先确认 `reviewer`（默认 `reviewer1`）；第二 reviewer 改成另一个名称即可独立保存。
3. “分析结果”先看 E1/E2 结构和 train-tertile 长度表，不必先翻 104 条。
4. 在复核区按子集/状态筛选；左侧点一条样本，右侧看原图、Gold、M1/M2/M3 渲染；
   **Gold 和每个模型输出都同时提供折叠 Raw**：Gold Raw 是 manifest `latex_raw`，
   模型 Raw 是 `raw_output`。
5. 错误样本勾选错误类型、特殊标记；E2 再判断 data issue；跨模型/QA 样本只记录备注或数据问题。
6. “保存并下一例”标为已复核；“保存草稿”用于暂不确定；保存后未复核筛选会刷新。
7. 右上角“导出复核 CSV”得到 `reports/phase5/e3_manual_review_web.csv`，本轮 reviewer1 已导出。
8. 页面当前显示：**单人复核完成（reviewer1，104/104）；第二 reviewer 待补**。

复核状态写 `data/app/cogniverse.sqlite3` 的 `e3_reviews`（reviewer + review_id 唯一），
不覆盖原始 `reports/phase5/e3_manual_review.csv`；两张 E2 检查图在
`reports/phase5/e3_e2_error_sheet.png`、`e3_e2_qa_sheet.png`。

### 6.5 复核状态（必须明确）

- **M3 是外部 adapter**，E3 只评测其冻结预测，不改变其 provenance；E2 的 490 条公式与 adapter train 有 459/490 精确标签重叠，E3 的 E2 比较仍受此限制。
- `review_mode = human_single_reviewer_completed`
- `human_reviewed = true`（仅 reviewer1；104/104）
- `two_person_reviewed = false`
- `reviewer2 = pending`
- 未计算 Cohen's kappa；没有双人仲裁。
- 若要满足 E3 规格的“两人复核典型案例”，需要在同一 104 条上补第二 reviewer，
  并对 20 条跨模型 + 14 条 QA + 10% 抽检做仲裁；这部分目前 **NOT_RUN**。

## 7. 结论

1. **E1 的重灾区与既有 Failure Analysis 一致**：integral_sum、subscript、nested 最低；plain 最高；长公式显著更难，M1 在 long 只有 9.12%。
2. **E2 的结构结论与 E1 同向**：上下标/积分最弱；M3 在 7 个 writer 上为 75.7%–95.7%，M2 为 45.7%–74.3%；M1 几乎在所有子组都很低。
3. **M3 不是“所有错误都更好”**：长公式和特定 writer 仍有大量错误；跨模型 1,055 条共同失败说明上下标/嵌套/求和积分是共同盲区。
4. **M1 的优势只在 96 条样本**（两个 VLM 都错、BTTR 对），不能改变总体排序；同时 M1 有更多 missing/extra/structure 和 invalid，说明它是“更容易结构崩溃”的模型。
5. **人工复核的可核查结论**：70 条错误样本中，人工标签以 substitution（58）、structure（30）、extra（27）为主；自动标签完全一致 55/70。5 条 M2 零样本样本被人工判为“仅花括号/布局差异”，提示严格 Norm-EM 会低估 M2；但该 5/70 是抽样描述，不是全量误差率。
6. **E3 的单人复核已完成**（reviewer1 104/104）；第二 reviewer/Cohen's kappa 仍未完成，因此不能写成“双人人工复核完成”。

## 8. 复现

```bash
# 生成分组、自动错误、固定 seed 复核样本与 HTML 包
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e3.py

# 生成图
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e3.py

# 检查产物/抽样计数
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e3.py

# Web 复核完成后：导出 reviewer1 的 CSV，并生成人工复核汇总
curl -sS -o reports/phase5/e3_manual_review_web.csv \
  'http://127.0.0.1:8110/api/v1/e3/export?reviewer=reviewer1'
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/summarize_e3_reviews.py
```

产物：

- `results/summary/e3_group_metrics.json` / `.csv`
- `results/summary/e3_error_auto.csv`
- `results/summary/e3_review_summary.json`
- `results/summary/e3_review_results.json`（human single review 汇总）
- `reports/phase5/e3_manual_review_web.csv`（reviewer1 导出）
- `reports/phase5/e3_manual_review.csv`
- `reports/phase5/e3_review_packet.html`
- `reports/phase5/e3_review_decisions.json`
- `reports/phase5/e3_e1_structure.png` / `e3_e1_length.png`
- `reports/phase5/e3_e2_structure.png` / `e3_e2_length.png`
- `reports/phase5/e3_error_types.png`
- `reports/phase5/e3_cross_model.png`
- `reports/phase5/e3_e2_error_sheet.png` / `e3_e2_qa_sheet.png`
