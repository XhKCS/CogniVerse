# 官方 SymLG 结构 ExpRate（冻结 E1 预测）

生成时间：2026-12-13T07:50:52.819358+00:00

## 口径

- 不重新推理；读取 `results/runs/phase5-e1-*/predictions.jsonl` 的冻结预测。
- Gold 使用 `data/manifests/test*.jsonl` 中的官方 caption LaTeX（`latex_raw`）。
- 预测使用模型的 `raw_output`，不是会合并相邻符号的 `latex_pred`；两者都按共享 tokenizer 重新输出为“token 间一个空格”的形式，使 `6 4 6` 保持 3 个符号节点，而不是合并成 `646`。这是保 token 的格式规范化，不改变公式内容。
- Gold 与预测分别经官方 `convert2symLG/tex2symlg` 转为 SymLG，再由 LgEval `evaluate` 比较。
- `ExpRate` 取 LgEval `FILES / Structure + Classes (*Final)`；`Structure` 行单独列为“仅结构”率。
- `status != ok` 的预测记为错误；合法预测但 `tex2symlg` 无法生成 SymLG 也记为错误。LgEval 对缺失输出文件同样记为错误。
- **Gold 来源限制**：BTTR 数据包只有 `caption.txt`，没有 InkML/LG。因此本表是官方转换器下的 **gold-LaTeX SymLG 协议**，不是从 InkML 独立重建真值图；报告中必须保留此限定。

## 逐 split 结果

| 模型 | Split | N | 官方 ExpRate | 仅结构率 | Objects | Relations | Gold SymLG | 预测 SymLG | 转换失败 | 无效预测 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | test2014 | 986 | 33.27% | 51.42% | 51.42% | 51.42% | 986/986 | 928/986 | 8 | 50 |
| M1 BTTR | test2016 | 1145 | 29.61% | 47.07% | 47.07% | 47.07% | 1145/1147 | 1072/1147 | 5 | 70 |
| M1 BTTR | test2019 | 1197 | 25.15% | 43.19% | 43.19% | 43.19% | 1197/1199 | 1100/1199 | 7 | 92 |
| M2 Qwen3-VL zero-shot | test2014 | 986 | 64.60% | 82.96% | 82.96% | 82.96% | 986/986 | 982/986 | 2 | 2 |
| M2 Qwen3-VL zero-shot | test2016 | 1145 | 58.25% | 80.96% | 80.96% | 80.96% | 1145/1147 | 1142/1147 | 0 | 5 |
| M2 Qwen3-VL zero-shot | test2019 | 1197 | 59.31% | 82.79% | 82.79% | 82.79% | 1197/1199 | 1191/1199 | 4 | 4 |
| M3 Qwen3-VL LoRA | test2014 | 986 | 66.73% | 83.87% | 83.87% | 83.87% | 986/986 | 985/986 | 0 | 1 |
| M3 Qwen3-VL LoRA | test2016 | 1145 | 61.92% | 85.15% | 85.15% | 85.15% | 1145/1147 | 1145/1147 | 1 | 1 |
| M3 Qwen3-VL LoRA | test2019 | 1197 | 63.16% | 82.54% | 82.54% | 82.54% | 1197/1199 | 1198/1199 | 0 | 1 |

## 与 Norm-EM 的逐样本一致性

| 模型 | Split | 两者都对 | 仅 Norm-EM | 仅 SymLG | 都错 |
| --- | --- | ---: | ---: | ---: | ---: |
| M1 BTTR | test2014 | 328 | 0 | 0 | 658 |
| M1 BTTR | test2016 | 332 | 0 | 7 | 806 |
| M1 BTTR | test2019 | 292 | 0 | 9 | 896 |
| M2 Qwen3-VL zero-shot | test2014 | 556 | 0 | 81 | 349 |
| M2 Qwen3-VL zero-shot | test2016 | 575 | 0 | 92 | 478 |
| M2 Qwen3-VL zero-shot | test2019 | 612 | 0 | 98 | 487 |
| M3 Qwen3-VL LoRA | test2014 | 656 | 0 | 2 | 328 |
| M3 Qwen3-VL LoRA | test2016 | 686 | 0 | 23 | 436 |
| M3 Qwen3-VL LoRA | test2019 | 729 | 0 | 27 | 441 |

“仅 Norm-EM”表示词法 token 完全相同但 SymLG 图不同（例如括号/结合方式导致的结构差异）；“仅 SymLG”表示词法不同但符号图相同（例如单 token 花括号、空格、`6 4 6` 与 `646` 的符号切分）。两者是不同口径，不能用一方替代另一方。

## 跨 split 微平均

| 模型 | N | 官方 ExpRate | 仅结构率 |
| --- | ---: | ---: | ---: |
| M1 BTTR | 3328 | 29.09% | 46.97% |
| M2 Qwen3-VL zero-shot | 3328 | 60.52% | 82.21% |
| M3 Qwen3-VL LoRA | 3328 | 63.79% | 83.83% |

## Gold 转换失败

- `test2016`：2 条官方 caption 无法被 `tex2symlg` 解析，已从官方分母排除：`crohme_test2016_UN_133_em_1136`, `crohme_test2016_UN_453_em_671`
- `test2019`：2 条官方 caption 无法被 `tex2symlg` 解析，已从官方分母排除：`crohme_test2019_UN19_1019_em_262`, `crohme_test2019_UN19_1045_em_651`

预测端的无效状态和转换失败不排除，按官方失败策略计错；逐条原因见 `results/summary/structural_exp_rate_conversion_failures.csv`。

## 与 Norm-EM 的关系

官方 SymLG 指标比较的是符号树结构与关系，不是层 A 的 `latex-v2-strict` 词法规范化精确匹配。两者不能混为同一指标；本表单独报告。若官方率与 Norm-EM 接近，只能说明两种口径在该数据上趋势一致，不能互相替代。

## 产物

- `results/summary/structural_exp_rate.json`
- `results/summary/structural_exp_rate.csv`
- `results/summary/structural_exp_rate_samples.csv`
- `results/summary/structural_exp_rate_conversion_failures.csv`
- `reports/phase5/structural_exp_rate.log`
