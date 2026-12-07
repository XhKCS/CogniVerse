# ADR 010：Web 端 BTTR 上传图片的二值化预处理

日期 2026-12-04。状态：已采用。关联 [ADR 005](005-web-app-architecture.md)、
[ADR 006](006-markdown-notes-and-cropping.md)。

## 背景

用户上传真实手写照片后，BTTR 输出乱码。同伴判断：BTTR 训练的是二值图像，
上传照片不是纯白底，因此应先二值化。检查代码后确认：

- 训练/评测 canonical PNG 是白底黑字；`src/cogniverse/training/bttr_data.py`
  在送入 BTTR 前做 `ImageOps.invert`，得到**黑底白字**。
- 推理 `src/cogniverse/models/bttr.py` 原来也只做灰度 + 反色，没有阈值。
- 手机照片纸面约 180–210 灰度、有阴影/噪声；反色后背景不是黑色而是深灰，
  与训练分布不一致。二值化的假设**合理**。

## 实验

在 16 张内部 val 图上同时构造“干净 canonical”和“灰底/渐变/噪声/略模糊”的
照片模拟图，用同一 checkpoint、beam 10 / max_len 200 比较：

| 预处理 | 干净 exact | 照片模拟 exact |
| --- | ---: | ---: |
| 原逻辑：灰度 + 反色 | 9/16 | 0/16 |
| 直接 Otsu | 0/16 | 6/16 |
| 自适应局部阈值 | 9/16 | 2/16 |
| 背景归一化 + Otsu（radius 10） | **9/16** | **9/16** |

直接 Otsu 在纯二值图上会把阈值取到 0（直方图只有 0/255），导致整图变黑；
背景归一化 + Otsu 既保留干净图，又把照片模拟从 0/16 提到 9/16。

真实上传照片（3 张，无 GT）二值化后视觉上干净，但 BTTR 输出仍然是乱码。
同一张 `0a97d60f…png` 上，Qwen 零样本输出
`$$(\lambda + \mu)A = \lambda A + \mu A$$`，LoRA 输出
`(\lambda+\mu)A=\lambda A+\mu A`，与照片内容一致。结论：**二值化是必要且合理的
预处理，但不是 BTTR 真实照片识别差的全部原因**；手写风格、笔画粗细、纸张线条
和训练域差异仍然存在。照片场景应优先用 VLM。

## 决策

1. 新增 `src/cogniverse/models/bttr_preprocess.py`：
   - `mode=false/none`：保持原灰度 + 反色，供离线评测；
   - `mode=auto`：仅对非二值图（midtone 比例 ≥5%）做处理；
     canonical CROHME 图直接走原路径，保证 Phase 2 评测可复现；
   - 非二值图：高斯背景估计 → 归一化 → Otsu → 输出黑底白字；
   - 浅色背景（纸面）取暗笔画，深色背景（黑板）取亮笔画；
   - 仅对照片路径追加 `max_width=450` 的宽度上限，把过宽照片缩到训练宽度
     的常见范围；二值 canonical 图不缩放。16 张照片模拟在该上限下仍为 9/16。
2. Web 使用独立的 `configs/bttr_web.yaml`（`binarize: auto`, `max_width: 450`）；
   `configs/bttr.yaml` 保持 `binarize: false`，离线 Phase 2 评测不变。
3. `scripts/start_demo.sh` 的 BTTR worker 使用 `configs/bttr_web.yaml`；
   `configs/app.yaml` 的 BTTR profile 同步指向该配置。
4. 单元测试覆盖：二值图走原路径、照片模拟变为 0/255、深色背景极性、
   关闭模式保留灰度、Web/离线配置开关。

## 后果

- Web 上传照片的 BTTR 输入更接近训练分布；内部 val 干净图的预处理路径不变。
- 真实照片仍可能识别失败；这是域偏移，不是单纯对比度问题。照片场景优先用
  VLM（零样本/LoRA），BTTR 作为专用基线展示其域限制。
- 没有把二值化/宽度归一化用于 Phase 2 训练/评测，因此历史指标和预测不被改写。
- 宽度上限让三张真实照片的输出从完全乱码变为更像公式（如
  `(\lambda+h)A=1A+uA`），但仍不是正确结果；这是域偏移，不是阈值单点问题。
- 二值化阈值/背景半径是固定规则（radius 10、midtone 5%），没有用官方 test
  调参；若后续做真实照片域适应，应单独建实验，不混入主结果。

## 备选方案

- **直接 Otsu 所有图**：干净二值图 0/16，不可用。
- **自适应阈值**：干净图保持 9/16，但照片模拟只 2/16，弱于背景归一化 + Otsu。
- **全局启用 auto**：会改变离线 BTTR 预测；用独立 Web 配置隔离。
- **重训/域适应 BTTR**：需要真实照片训练数据与 GPU 预算，超出本次修复范围。
