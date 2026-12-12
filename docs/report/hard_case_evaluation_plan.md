# Hard-case 增量训练评估方案（尚未训练）

日期 2026-12-10。对象：现有同伴 LoRA adapter（M3）。目标：判断从官方 **train**
中抽取长/嵌套/上下标密集样本，对已有 adapter 做进一步增量训练，是否可能提高
VLM 效果。**本文只做数据覆盖与实验设计，没有启动训练、没有用官方 test 调参。**

## 1. 数据采样结果

定义 hard-case（可复现）：

```text
nested OR integral_sum OR token_count >= 20 OR (#_ + #^) >= 3
```

数据文件：

- `data/hard_cases/hard_train.jsonl`：3,453 条
- `data/hard_cases/hard_dev.jsonl`：212 条
- `data/hard_cases/general_dev.jsonl`：229 条
- `data/hard_cases/summary.json`
- 生成脚本：`scripts/build_hard_case_manifests.py`

| 项目 | 数量 |
| --- | ---: |
| 我方 train 中 hard-case | 3,643 |
| 其中已在同伴 adapter train 8,194 内 | **3,368（92.5%）** |
| hard_train（排除 adapter val441 后） | 3,453 |
| hard_train 中 adapter 已见 | 3,368 |
| hard_train 中 adapter 未见 | **85** |
| hard_dev（adapter val441 的 hard 部分） | 212 |
| general_dev（adapter val441 的非 hard 部分） | 229 |

结构分布（hard_dev）：

```text
superscript 114, nested 95, fraction 94, subscript 91,
integral_sum 61, root 41, plain 10
```

## 2. 为什么不能期望“大幅提升”

这是关键判断：

1. **hard-case 不是新数据。** 3,368/3,453（97.5%）已经在 adapter 的训练集里；
   adapter 已训练 3 epoch（771 step，A10 约 75 min），val441 ExpRate 76.9%，
   epoch2 的 eval_loss 更低、epoch3 已出现轻微过拟合前兆。单纯“再抽 hard-case”
   主要是**重复已见样本**。
2. **只有 85 条 hard-case 是 adapter 未见的**（排除 adapter val 后）。
   85 条不足以独立训练，只能作为小增量或与已见 hard-case 混采。
3. 当前 M3 在官方 test 的 hard 结构上仍有 47–63% Norm-EM（v2）：
   这部分是真实的模型能力/格式问题，但**数据覆盖不是唯一原因**；容量、视觉分辨率、
   输出格式和上下标歧义都参与。
4. 对固定数据反复训练有**灾难性遗忘**风险：adapter 的格式优势（较少的
   `\to`/花括号问题）可能在增量训练后退化，plain/short 子集可能下降；adapter
   已经选择 epoch3，继续训练需要非常保守的学习率和 replay。

因此理性预期是：**可能有小幅 hard 子集提升，但不确定，且有整体回退风险；
不是“再加 hard-case 就一定更好”。**

## 3. 如果要试，建议的受控 pilot

### 3.1 基线与评估集

- 基线：当前 `checkpoints/qwen3vl_lora/phase4-cv-bundle/` adapter。
  **hard_dev 的逐样本基线尚未测**；pilot 第一步必须先在 212 条 hard_dev 和
  229 条 general_dev 上跑当前 adapter，记录 Norm-EM/SER/NED/render，不能直接假设。
- 开发集：
  - `hard_dev` 212：adapter 未训练；
  - `general_dev` 229：检查是否遗忘普通样本。
- 不使用我方 val884（827/884 已在 adapter 训练池）、不使用官方 test、不用 E2。

### 3.2 候选训练

只做一个小规模、可回退的 pilot：

- 从当前 adapter 初始化，继续 LoRA（不要从 base 重新训练）；
- 数据：`hard_train` 3,453 + 一定比例 general replay（例如 1,000–1,500 条
  adapter 已见普通样本），避免只学 hard 导致遗忘；
- 1 epoch 起步，必要时最多 2 epoch；记录实际 optimizer steps；
- 保持 P6 prompt、processor、图像预算、greedy 解码不变；
- 训练/验证日志、checkpoint、adapter SHA 全部保留；
- 先不要动官方 test；等 pilot 在 hard_dev/general_dev 上通过再讨论 E2。

### 3.3 Go / No-Go 标准

建议预先登记：

- `hard_dev` Norm-EM 相对基线 **+≥3 pp**，且配对 bootstrap 95% CI 不跨 0；
- `general_dev` Norm-EM 下降 **≤1 pp**；
- render/failure 不恶化，输出不出现新的格式退化；
- 训练成本可接受。

若 hard_dev 没有提升，或 general_dev 明显下降，停止，不进入正式训练。
如果通过，下一步只在 **E2 独立实拍**上验证；官方 test 仍应作为冻结证据，不能
用 test 反复挑选候选。

## 4. 结论与建议

- **不建议现在直接启动训练。** 主要原因是 hard-case 数据覆盖已达 92.5%，
  新增信息只有 85 条，收益不确定；现有 adapter 已有 3 epoch，重复训练更像
  reweighting/overfitting，而不是补足缺失数据。
- 如果目标是提高 hard-case 子集，**可以做上面的受控 pilot**（需你确认 GPU/时间）；
  但在 pilot 通过前，不能声称会提高整体表现。
- 如果目标是提高整体官方 test/实拍效果，优先级仍是：
  1. 层 A 评测已实施（v2），避免格式伪失败；
  2. 在 val/独立 dev 上测试 prompt/格式候选；
  3. E2 实拍数据完成后做真正的域偏移验证；
  4. hard-case 增量训练只作为 P2 可选项。

## 5. 产物

- `data/hard_cases/hard_train.jsonl`（3,453）
- `data/hard_cases/hard_dev.jsonl`（212）
- `data/hard_cases/general_dev.jsonl`（229）
- `data/hard_cases/summary.json`
- `scripts/build_hard_case_manifests.py`
- 失败分析：[failure_analysis.md](failure_analysis.md)
- 等价性审计：[latex-equivalence.md](latex-equivalence.md)
