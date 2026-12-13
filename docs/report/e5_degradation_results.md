# E5：合成退化鲁棒性实验结果

> 运行日期：2026-12-12 至 2026-12-13  
> 数据：CROHME test2019 结构分层 200 条原始公式 × 7 个条件  
> 模型：M1 BTTR、M2 Qwen3-VL-4B-Instruct 零样本、M3 Qwen3-VL-4B LoRA  
> 指标：`latex-v2-strict` Norm-EM；所有数字来自 `results/runs/phase5-e5-*/scored/metrics.json`

## 1. 目的与边界

E5 回答的是：**同一批官方 test 公式在受控图像退化下，三个模型的精度下降是否不同，哪类退化最致命。** 它不是新的独立测试集，也不是真实照片实验。200 条源公式各自生成 6 个退化副本，因此每个模型有 1,400 条预测（200×7；三个模型共 4,200 条），但统计单位仍是 200 条源公式；这些预测是重复测量（repeated measures），不能把 N 当作 1,400。所有区间使用按 `sample_id` 配对的 bootstrap。

E5 只选 `test2019`，因为该 split 最大（1,199 条）且已有 E1 完整基线。选择只看 gold 的结构标签和长度，不看任何模型输出；变换参数先在 val 上做可读性校准并冻结，之后才对 test 子集执行，没有用 test 结果回调参数。

## 2. 固定子集

选择规则：

- 主结构优先级：`integral_sum > root > fraction > superscript > subscript > plain`，按 test2019 的分布比例分配 200 个配额；
- 每个主结构内部按 gold token 长度分箱（`<10`、`10–14`、`15–19`、`20–29`、`30+`）比例抽样；
- 每个规范化 `latex_target` 最多保留一条，避免近似重复公式；
- 固定 seed 42，候选顺序由 `sha256(seed:stratum:length_bin:sample_id)` 决定。

| 主结构 | test2019 条数 | 配额/选中 |
| --- | ---: | ---: |
| integral_sum | 138 | 23 |
| root | 191 | 32 |
| fraction | 235 | 39 |
| superscript | 209 | 35 |
| subscript | 106 | 18 |
| plain | 320 | 53 |
| **合计** | **1,199** | **200** |

选中集合中带 `nested` 标签的有 32 条；长度分布为 `<10` 85、`10–14` 45、`15–19` 21、`20–29` 34、`30+` 15。200 条公式的规范化标签与同伴 adapter 训练 manifest 的精确重叠为 **0/200**（独立复核；test2019 全量也只有 3/1,199），因此 E5 的 M3 clean 结果不是“公式已见过”的解释。

## 3. 退化条件

| 条件 | 变换 | 参数 |
| --- | --- | --- |
| `clean` | 原始 canonical PNG（白底黑字） | — |
| `blur_light` | 高斯模糊 | base σ=0.7 × `clamp(min(H,W)/100, 0.75, 1.5)` |
| `blur_heavy` | 高斯模糊 | base σ=1.5 × 同一尺度因子 |
| `rotate_light` | 旋转 + 白底扩展 | 角度 U(−5°, +5°)，`expand=True` |
| `rotate_heavy` | 旋转 + 白底扩展 | 角度 U(−12°, +12°)，`expand=True` |
| `illumination_light` | gamma + 方向性阴影 | γ=0.85，阴影深度 0.12 |
| `illumination_heavy` | gamma + 方向性阴影 | γ=0.65，阴影深度 0.30 |

所有随机量由 `sha256(seed:sample_id:condition)` 派生，逐样本固定；变换实现见 `src/cogniverse/data/degrade.py`，协议见 `configs/e5_degradation.yaml`。旋转使用白色填充而不是黑色，因为源图是白纸黑字；`expand` 保证不裁断笔画。阴影方向在每次变换中随机（由同一样本哈希派生），以覆盖不同方向的偏暗，而不是固定一个角。

变换后的图像统计（200 条均值，`reports/phase5/e5_image_stats.json`）也说明退化确实改变了输入，而不是只改了标签：

| 条件 | 背景中位数 | 中间调比例 | 边缘方差 | 深色像素比例 | 中位尺寸 |
| --- | ---: | ---: | ---: | ---: | --- |
| clean | 255.0 | 0.000 | 1,476.9 | 0.067 | 301×114 |
| blur_light | 255.0 | 0.090 | 498.1 | 0.053 | 301×114 |
| blur_heavy | 255.0 | 0.160 | 142.0 | 0.015 | 301×114 |
| rotate_light | 255.0 | 0.028 | 875.2 | 0.052 | 303×125 |
| rotate_heavy | 255.0 | 0.026 | 725.8 | 0.044 | 311×146 |
| illumination_light | 241.9 | 0.302 | 1,336.8 | 0.067 | 301×114 |
| illumination_heavy | 223.2 | 0.684 | 1,147.5 | 0.067 | 301×114 |

重模糊把边缘方差从 1,476.9 降到 142.0，同时深色像素比例从 0.067 降到 0.015；亮度/阴影主要把背景压到 223–242 并引入大量中间调。旋转主要扩大画布（中位高度 114→146）。

**val 校准：** 在 `val.jsonl` 上按结构选 6 条，生成全部 7 个条件并人工检查可读性；校准图 `reports/phase5/e5_val_calibration.png`。参数在选择后冻结，test 只执行固定变换。

![E5 val 校准：6 条 val 公式 × 7 个条件](../../reports/phase5/e5_val_calibration.png)

固定定性示例（两条 test2019 公式，选择规则只看结构，不看模型输出）：

![E5 定性示例：nested 与 integral/sum 两条公式 × 7 条件](../../reports/phase5/e5_examples.png)

## 4. 模型与推理协议

| 模型 | 配置 | 说明 |
| --- | --- | --- |
| M1 BTTR | `configs/bttr.yaml` | 与 E1 相同的 legacy 灰度反转，`binarize: false`；用于隔离图像退化本身，不切换到 E2 的 `always` |
| M2 Qwen 零样本 | `configs/vlm_zero.yaml` | P6 prompt、greedy、`max_new_tokens=256`，与 E1 相同 |
| M3 Qwen LoRA | `configs/vlm_lora.yaml` + 同伴 adapter | 与 E1 相同；adapter 是外部产物 |

每个模型 × 条件运行 200 条，`batch=1`，失败样本保留在分母。E5 的输入图分别位于 `data/e5/<condition>/`，每个条件有独立的 manifest 与 fingerprint；`sample_id` 在条件之间保持一致，便于配对。

## 5. 结果

### 5.1 条件主表

三个模型各 7 个条件、每个条件 200 条，全部覆盖并评分（`scripts/check_e5_completeness.py` 通过）。

| 条件 | M1 BTTR | M1 Δ | M2 零样本 | M2 Δ | M3 LoRA | M3 Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| clean | 25.50% | — | 54.00% | — | 65.50% | — |
| blur-light | 21.50% | −4.00 | 57.00% | +3.00 | 65.00% | −0.50 |
| blur-heavy | **3.50%** | **−22.00** | 56.50% | +2.50 | 66.00% | +0.50 |
| rotate-light | 26.00% | +0.50 | 55.00% | +1.00 | 66.50% | +1.00 |
| rotate-heavy | 25.00% | −0.50 | 54.00% | 0.00 | 68.00% | +2.50 |
| illumination-light | 25.00% | −0.50 | 55.50% | +1.50 | 67.00% | +1.50 |
| illumination-heavy | **6.50%** | **−19.00** | 53.00% | −1.00 | 64.00% | −1.50 |

配对 bootstrap（5,000 次，按 sample_id）：

- M1 的 blur-heavy **−22.00 pp**（95% CI [−28.0, −16.5]）和 illumination-heavy **−19.00 pp**（[−25.0, −13.5]）区间都不含 0；其余条件区间含 0。
- M2 的所有条件区间都含 0（−1.0 到 +3.0 pp）；M3 的所有条件区间也含 0（−1.5 到 +2.5 pp）。
- M3 在全部 7 个条件上仍是绝对值最高的模型；M2 与 M3 的差距从 clean 的 +11.5 pp 变为 8.0–14.0 pp，退化没有改变三模型排序。

![E5 三模型鲁棒性曲线](../../reports/phase5/e5_degradation.png)

### 5.2 结构与失败

只看两个真正造成大幅下降的重条件（blur-heavy + illumination-heavy），按主结构计算平均 Δ：

| 主结构 | N | M1 clean | M1 平均 Δ | M2 clean | M2 平均 Δ | M3 clean | M3 平均 Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| integral_sum | 23 | 17.4% | −13.0 | 26.1% | +4.3 | 47.8% | 0.0 |
| root | 32 | 31.2% | −26.6 | 59.4% | +1.6 | 71.9% | +1.6 |
| fraction | 39 | 28.2% | −24.4 | 51.3% | −5.1 | 56.4% | +5.1 |
| superscript | 35 | 20.0% | −14.3 | 51.4% | +1.4 | 51.4% | −1.4 |
| subscript | 18 | 33.3% | **−30.6** | 44.4% | 0.0 | 83.3% | **−8.3** |
| plain | 53 | 24.5% | −17.9 | 69.8% | +2.8 | 79.2% | −2.8 |

![E5 重退化下的结构差异](../../reports/phase5/e5_structure_drop.png)

**条件内“clean-correct → wrong”** 比总体 Δ 更能看出退化是否真的破坏了已学会的样本：

| 模型 | clean-correct | 最差条件 | 变错/clean-correct | 被救回 |
| --- | ---: | --- | ---: | ---: |
| M1 BTTR | 51 | blur-heavy | 44/51（86.3%） | 0 |
| M1 BTTR | 51 | illumination-heavy | 39/51（76.5%） | 1 |
| M2 零样本 | 108 | rotate-light / rotate-heavy | 11/108（10.2%） | 13 / 11 |
| M3 LoRA | 131 | blur-heavy / illumination-heavy | 8/131（6.1%） | 9 / 5 |

失败码：M1 每个条件 4.0%–7.5% failure，几乎全是 `UNBALANCED_BRACES`（每条件 8–14 条）；M2 只有 clean 1 条 `TRUNCATED`，其余条件 0 failure；M3 只有 clean/illumination-heavy 各 1 条 `UNBALANCED_BRACES`。Qwen 两条路线在退化下仍保持 renderable。

### 5.3 主要观察

1. **BTTR 的脆弱点是“笔画被抹平/背景变灰”，不是几何位置。** 重模糊把 clean 25.5% 打到 3.5%，重亮度/阴影打到 6.5%；但轻/重旋转、轻模糊、轻亮度都在 ±0.5 pp 内。M1 在 51 条 clean-correct 中，重模糊丢掉 44 条、重阴影丢掉 39 条，而旋转只丢 5–10 条。
2. **Qwen 零样本对全部 6 个退化都稳。** 绝对值 53.0%–57.0%，相对 clean 的配对 Δ 在 −1.0 到 +3.0 pp，所有 CI 含 0；重模糊下 15 条被救回、10 条变错，净 +2.5 pp。它更像是在读整体结构，而不是依赖清晰边缘。
3. **LoRA 没有把这种鲁棒性换掉。** M3 全部条件 64.0%–68.0%（clean 65.5%），配对 Δ −1.5 到 +2.5 pp，CI 全含 0；重模糊 +0.5 pp、重旋转 +2.5 pp。M3 仍保持最高绝对值。
4. **结构上，BTTR 的 subscript/root/fraction 在重退化下损伤最大**（−30.6/−26.6/−24.4 pp）；M3 只有 subscript 明显（−8.3 pp）和 plain（−2.8 pp），fraction 甚至 +5.1 pp；M2 的 fraction 为 −5.1 pp，其余结构为 −0.0 到 +4.3 pp。
5. **不要把“轻模糊提升”当成真实增益。** M2 的 +3.0 pp、M3 的 +0.5 pp 都伴随 5–15 条样本互换，CI 含 0；更合理的解释是轻模糊去掉了细小噪声、改变了 beam/生成路径，而不是模型真的“更懂数学”。

![E5 固定定性示例](../../reports/phase5/e5_examples.png)

## 6. 解释与限制

- **重复测量，不是 1,400 条独立样本（每个模型；三模型共 4,200 条）。** 所有差值都在同一 `sample_id` 上配对；区间只反映这 200 条源公式的抽样不确定性，不覆盖训练随机性。
- **只覆盖 test2019。** 子集按结构比例抽取，不是 test2019 的简单随机样本；E5 的 clean 值（M1 25.5%、M2 54.0%、M3 65.5%）与 E1 全量 test2019（24.35% / 51.04% / 60.80%）不完全相同，不能把 E5 绝对值直接替换 E1 主表。
- **合成退化不是实拍。** 模糊/旋转/亮度只模拟一部分手机拍摄误差；没有透视、纸张纹理、阴影形状、压缩噪声和真实书写变化。E2 的实拍结论与 E5 分开表述。
- **M1 的预处理是 E1 的 legacy 反转。** E5 固定 `configs/bttr.yaml`（`binarize: false`），没有使用 E2 的 `binarize: always`；因此 M1 对亮度/阴影的下降同时包含“输入变灰”和“模型本身”的因素，不能单独归因于网络。该选择是为了与 E1 保持单变量，而不是声称它是照片场景的最优预处理。
- **M3 是外部 adapter。** 200 条选中公式与 adapter train 的精确标签重叠为 0/200，但这不等于预训练语料无污染；Qwen3-VL 的预训练数据仍无法审计。
- **指标是 Norm-EM。** E1 主实验已补官方 SymLG 结构 ExpRate（见 [官方 SymLG 结构 ExpRate](structural_exp_rate.md)），但 E5 的 21 个退化 run 仍只报告 Norm-EM；不对 E5 做 SymLG 转换，避免把两种口径混在同一张退化表里。失败样本保留在分母，render/failure 只作诊断。
- **单 seed、单卡共享环境。** 变换本身是确定性的；时延受同卡其他用户任务影响，不能把 E5 的 p50/p95 当作模型效率结论。

## 7. 复现

```bash
# 1) val 校准（只生成图，不跑模型）
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/calibrate_e5_degradation.py

# 2) 生成 200 条 × 7 条件的冻结数据
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/build_e5_degradation.py --n 200 --seed 42

# 3) 运行 3 模型 × 7 条件（需用户确认；仅 GPU 0）
CONFIRM=E5 scripts/run_phase5_e5.sh

# 4) 配对汇总与图
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e5_degradation.py

# 5) 完整性检查：3 模型 × 7 条件 × 200 条
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e5_completeness.py
```

产物：

- `results/summary/e5_degradation_results.json` / `.csv`
- `reports/phase5/e5_degradation_summary.md` / `e5_degradation_tables.md`
- `reports/phase5/e5_degradation.png` / `.svg`
- `reports/phase5/e5_structure_drop.png` / `.svg`
- `reports/phase5/e5_examples.png`
