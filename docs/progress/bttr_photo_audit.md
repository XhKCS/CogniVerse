# BTTR 真实照片识别审计

日期 2026-12-04。范围：回答“当前 BTTR 的训练和推理是否正确、为什么真实照片仍然
是乱码、为什么同伴的 BTTR 更好”。不重新训练，不修改官方 test。

## 1. 训练/推理一致性检查

| 检查 | 结果 |
| --- | --- |
| 训练 canonical PNG | 白底黑字；`prepare.py` 从官方 BMP 反转得到 |
| 训练输入 | `bttr_data.to_bttr_tensor` 再反转为黑底白字 |
| Web 推理输入 | `bttr_preprocess.to_bttr_input` 对 canonical 图做同一反转 |
| 同一 canonical 图的训练/推理张量 | 逐元素相等（验证图 `2009210-947-189`） |
| checkpoint | `best-025-006786.ckpt`，SHA `ef8987de…`，`val_norm_em=0.6900`（beam 3）；正式 beam 10 复评 70.02% |
| 干净 val 样例 | `101_edwin` 输出 `S=(\sum_{i=1}^{n}\theta_i-(n-2)\pi)r^2`，与 GT 一致 |
| 训练曲线 | 30 epoch，train loss 0.0459，val Norm-EM 0.6900；无 NaN/截断异常 |
| split | writer-group disjoint；val 与 train 无同 writer 组 |

结论：**没有发现极性、checkpoint、词表、mask、beam 或训练标签的明显 bug**。
当前 BTTR 在 CROHME 域内是正常工作的。

## 2. 真实照片为什么仍然失败

### 2.1 二值化能改善对比度，但不能消除域偏移

对 16 张内部 val 做“干净 canonical vs 灰底/渐变/噪声照片模拟”：

| 预处理 | 干净 exact | 照片模拟 exact |
| --- | ---: | ---: |
| 原灰度 + 反色 | 9/16 | 0/16 |
| 背景归一化 + Otsu | 9/16 | 9/16 |

真实上传照片二值化后视觉上干净，但 BTTR 输出仍近似乱码；同一张
`0a97d60f…png` 上 Qwen 零样本输出 `(\lambda+\mu)A=\lambda A+\mu A`，说明图像
内容本身是可读的，差异来自 BTTR 的域/尺度敏感性。

### 2.2 尺度很敏感

把三张真实照片二值化后缩放到不同高度/宽度，输出会明显变化：

- `0a97d60f…`：原尺寸 `f(f,f0...)`；高 80/宽 450 → `(\lambda+h)A=1A+uA`
  （结构已接近，但符号仍错）。
- `8961e13e…`：原尺寸乱码；宽 450 → `\lambda(A+B)=1A+\lambda B`。
- 但 **统一缩放会伤害 CROHME 干净图**：16 张干净 val 从 9/16 降到 5/16（高 80/96）。
  照片模拟统一高 80 也从 9/16 降到 4/16。

因此没有启用“所有输入都 resize 到 80”；只在照片路径上加了保守的
`max_width=450` 上限。该上限在 16 张照片模拟上保持 9/16，干净二值图不缩放；
三张真实照片的输出从完全乱码变为更像公式，但符号仍错。

### 2.3 结论

真实照片失败的主因是**训练域与拍摄域不一致**（手写风格、笔画粗细、纸张横线、
拍摄尺度），不是“没有二值化”这一个单点。二值化是必要的第一步，但不足以让
BTTR 达到 VLM 的照片水平。

## 3. 与同伴 BTTR 的差异（已拿到 bundle）

同伴 `bttr_bundle.zip` 提供 `official-seed7/best.ckpt`（SHA
`1d5a08be…493f03`），官方上游代码零修改，seed7/60 epoch/val441，val ExpRate
0.5669；官方 test 2014/2016/2019 为 0.3327/0.3182/0.2961（外部结果）。

交叉测试同一张 `0a97d60f…png`：

```text
我方模型 + 我方预处理： ( \lambda + h ) A = 1 A + u A
seed7 + 我方预处理：    ( A + \mu ) A = 1 A + \mu A
seed7 + 同伴预处理：    ( A + \mu ) A = A_A A + \mu A
```

同伴预处理（边缘极性 + 单行高 100 + 全局 Otsu）在样例 001 上复现其 README 输出；
seed7 在两张简单照片上比我们的模型更接近公式，但第三张仍错。结论：**模型差异
是主要因素，预处理是第二因素**；我方没有极性/checkpoint bug。差异来源是训练
数据/轮数/seed/选模，而不是某一行写反。

已把 seed7 作为第四个 Web 模型 `bttr_seed7` 接入，保留我方 `bttr` 作为对照；
详见 `docs/progress/bttr_seed7.md` 与 ADR 011。

## 4. 当前处理

- Web BTTR 已启用 `binarize: auto`（见 ADR 010），离线评测保持 `binarize: false`；
- 仅在照片路径启用 `max_width=450`，二值 canonical 图不缩放；未启用统一 resize，
  因为干净 val 和照片模拟都显示会伤害指标；
- 照片场景建议使用 Qwen 零样本/LoRA；BTTR 继续作为 CROHME 专用基线；
- 同伴 seed7 已作为第四个 Web 模型 `bttr_seed7` 接入，使用其包内预处理；
  我方 `bttr` 保留作对照；
- 证据：[bttr_audit.json](../../reports/phase4/bttr_audit.json)、
  [binarize_probe/](../../reports/phase4/binarize_probe/)。
