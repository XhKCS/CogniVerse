# E1：官方 SymLG 结构 ExpRate

> 运行日期：2026-12-13  
> 数据：CROHME test2014 / test2016 / test2019（986 / 1,147 / 1,199 条）  
> 模型：M1 BTTR、M2 Qwen3-VL-4B-Instruct 零样本、M3 Qwen3-VL-4B LoRA  
> 指标：官方 `tex2symlg` + LgEval SymLG ExpRate；不重新推理  
> 证据：`results/summary/structural_exp_rate.json`、`results/summary/structural_exp_rate.csv`、`reports/phase5/structural_exp_rate.md`

## 1. 目的与结论边界

本实验补的是 E1 的**官方结构指标**：用 CROHME 2019 官方的 LaTeX→SymLG 转换器和
LgEval，把每条预测与 gold 转成“符号节点 + 空间关系边”的符号标签图，再判断整张图
是否与 gold 完全一致。它不是层 A 的 `latex-v2-strict` 词法精确匹配（Norm-EM），
也不是层 B 的放宽诊断。

结论边界：

- 只评测 E1 的 3,332 条官方 test / 模型；不涉及 E2 实拍、E5 退化或 E4。
- 不重新跑模型；输入是 `results/runs/phase5-e1-*/predictions.jsonl` 的冻结预测。
- gold 使用 BTTR 数据包自带的官方 CROHME caption LaTeX。BTTR 数据包没有测试
  InkML/LG，因此本表是 **gold-LaTeX SymLG 协议**，不是从 InkML 独立重建真值图。
- 不把本表写成 CROHME 排行榜复现；不与 Norm-EM 混成同一列。

## 2. 此前缺什么、现在补了什么

此前仓库已有：

- 官方工具链缓存：`convert2symLG/tex2symlg`、LgEval `evaluate`、`msg_debug`；
- Phase 1 的小夹具已验证 `same.lg=Correct`、`changed.lg=Incorrect`；
- E1 每个 run 的完整冻结预测、manifest 和 gold caption；
- 层 A/B 的词法评分和失败分析。

此前缺的是**全量评测本身**，不是模型推理：

1. 把 3,332 条 gold 和 9,996 条预测全部转成 SymLG；
2. 用 LgEval 逐 split 比较，解析 `FILES / Structure + Classes (*Final)`；
3. 定义失败策略：无效预测、转换失败、gold 转换失败分别怎么计数；
4. 处理 Pandoc 的符号切分差异（`6 4 6` vs `646`），否则会把词法正确的预测判错；
5. 把覆盖率和与 Norm-EM 的差异写进报告，而不是只给一个百分数。

仍然缺、但**不影响本表口径**的是官方 test InkML/LG 归档。若要求“从 InkML 笔画图
独立生成 gold SymLG”，需要额外下载并核验这些归档；当前 gold-LaTeX 协议是
CROHME 2019 Task 2（LaTeX 输出系统）所用的转换路径。

## 3. 协议

### 3.1 Gold

- 来源：`data/manifests/test*.jsonl` 的 `latex_raw`，即官方 CROHME caption；
- 覆盖：test2014 986/986、test2016 1,145/1,147、test2019 1,197/1,199；
- 极少数 caption 本身不是合法 LaTeX（例如 `\frac` 参数缺失），`tex2symlg` 无法
  生成 SymLG；这些样本从官方分母排除并在第 6 节列出 ID。

### 3.2 Prediction

- 使用模型的 `raw_output`，不使用 `latex_pred`；
- `latex_pred` 由 `analyze_latex` 重新拼接，会合并相邻数字/字母（`6 4 6`→`646`），
  改变 SymLG 的符号节点数；
- `raw_output` 保留模型自己的 token 序列；`status != ok` 的预测计错，不转换。

### 3.3 Token 保持规范化

gold 与预测都按共享 tokenizer 重排为“token 间一个空格”：

```text
\frac { 646 } { 9 }  ->  \frac { 6 4 6 } { 9 }
```

该步骤只插入分隔符，不改变符号、顺序或结构；它使 Pandoc/MathML 把每个数字/字母
保持为独立符号节点，与 CROHME caption 的符号切分一致。转换器仍然是官方
`tex2symlg`，没有改写 `process_mml.py` 或 `mml2lg.pl`。

### 3.4 Conversion 与 LgEval

```text
LaTeX (token-separated, $...$) --tex2symlg--> .lg (SymLG)
pred/*.lg + gold/*.lg --LgEval evaluate--> Results/Summary.txt
```

- 转换器：`.cache/phase1/official/lgeval/convert2symLG`
- `crohmelib` 用于 InkML→LG；本协议从 LaTeX 出发，因此不调用 `crohmelib`
- LgEval：`.cache/phase1/official/lgeval`，commit
  `c94f6dd2d965bb8faabf0680d1a4fde7761d76cc`
- `msg_debug`：`dbadd74ef1f6c06129e0361be03d47a7ceab7c43`
- Pandoc：2.9.2.1（缓存中的本地解包）
- **编码补丁**：`mml2lg.pl` 对个别 Unicode 符号会写出非 UTF-8 字节，官方
  `update_nodeTags.py` 用默认 UTF-8 读取时会整 shard 崩溃（初跑 Qwen test2016
  因此丢了 226 个文件）。我们在**每个 worker 的 converter 副本**中把读取/写入
  改为 `encoding='utf-8', errors='replace'`，仅影响非法字节，不改变图比较逻辑；
  重跑后 Qwen test2016 覆盖 1,142/1,142。

### 3.5 指标与失败策略

- **官方 SymLG ExpRate**：LgEval `FILES / Structure + Classes (*Final)`；
- **仅结构率**：LgEval `FILES / Structure`，忽略符号类别；
- 无效预测（`status != ok`）计错；
- `status == ok` 但 `tex2symlg` 无法生成 SymLG 的预测计错；
- LgEval 对缺失输出文件计错（`Correct.csv` 记为 `Incorrect`）；
- gold 转换失败从分母排除，并单独报告覆盖率。

## 4. 结果

官方 SymLG ExpRate（`FILES / Structure + Classes`）：

| 模型 | test2014 (986) | test2016 (1,145) | test2019 (1,197) | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 29.61% | 25.15% | **29.09%** |
| M2 Qwen 零样本 | 64.60% | 58.25% | 59.31% | **60.52%** |
| M3 Qwen LoRA | 66.73% | 61.92% | 63.16% | **63.79%** |

仅结构率（`FILES / Structure`）：

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 51.42% | 47.07% | 43.19% | **46.97%** |
| M2 Qwen 零样本 | 82.96% | 80.96% | 82.79% | **82.21%** |
| M3 Qwen LoRA | 83.87% | 85.15% | 82.54% | **83.83%** |

三个 split 的官方 ExpRate 排序都是 **M3 > M2 > M1**；仅结构率的排序也相同。
M3 相对 M2 的合并优势为 **+3.27 pp**（63.79% vs 60.52%），M2 相对 M1 为
**+31.43 pp**。这与 Norm-EM 的排序一致，但绝对值和差距不同：官方 SymLG 对
“结构正确但写法紧凑”的预测更宽容。

## 5. 与 Norm-EM 的逐样本一致性

| 模型 | Split | 两者都对 | 仅 Norm-EM | 仅 SymLG | 都错 |
| --- | --- | ---: | ---: | ---: | ---: |
| M1 BTTR | test2014 | 328 | 0 | 0 | 658 |
| M1 BTTR | test2016 | 332 | 0 | 7 | 806 |
| M1 BTTR | test2019 | 292 | 0 | 9 | 896 |
| M2 Qwen 零样本 | test2014 | 556 | 0 | 81 | 349 |
| M2 Qwen 零样本 | test2016 | 575 | 0 | 92 | 478 |
| M2 Qwen 零样本 | test2019 | 612 | 0 | 98 | 487 |
| M3 Qwen LoRA | test2014 | 656 | 0 | 2 | 328 |
| M3 Qwen LoRA | test2016 | 686 | 0 | 23 | 436 |
| M3 Qwen LoRA | test2019 | 729 | 0 | 27 | 441 |

**关键观察：在全部 9 个 model/split 中，`仅 Norm-EM` 都是 0。** 也就是说，
所有层 A 词法精确匹配的样本也都通过了 SymLG 结构检查；官方率高于 Norm-EM 的
部分，全部来自“写法不同但符号图相同”的样本：

- Qwen 零样本的官方率比 Norm-EM 高 8.2–8.3 pp（test2014/2016/2019），主要来自
  `q_t` vs `q_{t}`、`$...$`、`\left...\right`、`\ `、`\prime` vs `'` 等格式差异；
- Qwen LoRA 高 0.2–2.4 pp，说明 adapter 的 LaTeX 写法更接近 gold；
- BTTR 高 0–0.8 pp，因为 BTTR 本身输出空格分隔 token，与 caption 风格接近。

这验证了官方指标不是 Norm-EM 的“重复计算”：它确实改变了正确集合，但方向是
**把格式等价项从错误改为正确**，而不是把真实错误改对。不能反过来把官方率
与 Norm-EM 的差值解释为“符号识别提升”。

## 6. 覆盖率与转换失败

| Split | Gold SymLG | Gold 失败 | 说明 |
| --- | ---: | ---: | --- |
| test2014 | 986/986 | 0 | 全部转换 |
| test2016 | 1,145/1,147 | 2 | `crohme_test2016_UN_133_em_1136`、`crohme_test2016_UN_453_em_671` |
| test2019 | 1,197/1,199 | 2 | `crohme_test2019_UN19_1019_em_262`、`crohme_test2019_UN19_1045_em_651` |

预测端覆盖（无效状态与 `tex2symlg` 失败均计错，不从分母删除）：

| 模型 | Split | 有效预测 | 无效状态 | 转换失败 | 预测 SymLG |
| --- | --- | ---: | ---: | ---: | ---: |
| M1 BTTR | test2014 | 936 | 50 | 8 | 928/986 |
| M1 BTTR | test2016 | 1,077 | 70 | 5 | 1,072/1,147 |
| M1 BTTR | test2019 | 1,107 | 92 | 7 | 1,100/1,199 |
| M2 Qwen 零样本 | test2014 | 984 | 2 | 2 | 982/986 |
| M2 Qwen 零样本 | test2016 | 1,142 | 5 | 0 | 1,142/1,147 |
| M2 Qwen 零样本 | test2019 | 1,195 | 4 | 4 | 1,191/1,199 |
| M3 Qwen LoRA | test2014 | 985 | 1 | 0 | 985/986 |
| M3 Qwen LoRA | test2016 | 1,146 | 1 | 1 | 1,145/1,147 |
| M3 Qwen LoRA | test2019 | 1,198 | 1 | 0 | 1,198/1,199 |

`results/summary/structural_exp_rate_conversion_failures.csv` 逐条记录
`invalid_prediction_status` 与 `tex2symlg_no_output` 的 sample_id。M1 的
无效状态主要是 `UNBALANCED_BRACES`；M2/M3 的失败主要是少量格式/宏导致
`tex2symlg` 无法生成 SymLG。

**编码补丁的覆盖影响**：初跑时 Qwen test2016 的两个 worker 因 `update_nodeTags.py`
读取非 UTF-8 字节崩溃，导致 226 个文件被整 shard 丢弃；补丁后重跑为
1,142/1,142（有效预测），本节和上表使用的是补丁后的结果。该补丁不改变图比较
逻辑，只把非法字节替换为 U+FFFD。

## 7. 限制

1. **gold 来源**：gold 是官方 caption LaTeX，不是 InkML 派生图。对本课程“LaTeX
   输出系统”的评测这是官方转换路径，但不能写成“独立重建 CROHME 真值图”。
2. **token 规范化**：为了让符号节点与 CROHME caption 对齐，输入被重排为 token
   间一个空格；这是固定的、与 test 结果无关的预处理，但确实会让 `\sin{\theta}`
   与 `\sin\theta` 这类写法在 SymLG 上更容易一致。
3. **分母差异**：test2016/test2019 各有 2 条 gold caption 无法转换，官方分母分别
   为 1,145 / 1,197；与 Norm-EM 的 1,147 / 1,199 不完全相同。
4. **不是排行榜数字**：模型是本地重训/外部 adapter，gold 是 caption-LaTeX 口径，
   不能把本表与论文表格直接对齐。
5. **E2/E5 未做**：E2 实拍和 E5 退化仍只报告 Norm-EM；不要把 E1 的 SymLG 结果
   外推到它们。

## 8. 复现

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
.cache/phase1/official/.venv/bin/python scripts/evaluate_structural_exp_rate.py --jobs 8
.cache/phase1/official/.venv/bin/python scripts/check_structural_exp_rate.py
PYTHONPATH=src .cache/phase1/official/.venv/bin/python scripts/summarize_phase5.py
```

`--reuse-conversion --reuse-eval` 可在已有 SymLG / LgEval 结果上快速重建汇总；
不会重新推理，也不会修改 `results/runs` 下的原始预测。

## 9. 产物

```text
results/summary/structural_exp_rate.json             完整结果、覆盖率、工具版本
results/summary/structural_exp_rate.csv              逐模型/split 表
results/summary/structural_exp_rate_samples.csv      逐样本官方正确性
results/summary/structural_exp_rate_conversion_failures.csv  转换/无效预测清单
reports/phase5/structural_exp_rate.md                自动生成的证据表
reports/phase5/structural_exp_rate.log               运行日志
scripts/evaluate_structural_exp_rate.py              评测脚本
scripts/check_structural_exp_rate.py                 不变量检查
```
