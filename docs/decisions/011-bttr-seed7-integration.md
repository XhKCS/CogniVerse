# ADR 011：同伴 BTTR seed7 checkpoint 的整合

日期 2026-12-07。状态：已采用。关联 [ADR 010](010-bttr-binarization.md)、
[BTTR 照片审计](../progress/bttr_photo_audit.md)。

## 背景

用户发现同伴用官方 BTTR 代码另行训练的一版模型在真实手写照片上明显好于本仓库
Phase 2 基线，并以 `bttr_bundle.zip` 提供 checkpoint、训练脚本、数据和样例。
需要判断是否是我方训练错误，并把同伴模型放入 Web 供实际测试。

## 检查结果

- 同伴 checkpoint：`official-seed7/best.ckpt`，SHA
  `1d5a08be…493f03`；上游 BTTR 同一 commit，官方代码零修改。
- 训练：seed 7、60 epoch、内部 val441，best epoch44，val ExpRate 0.5669。
- 官方 test（外部）：2014 0.3327 / 2016 0.3182 / 2019 0.2961。
- 同伴预处理：边缘中位数判极性；高>120 且宽高比≥3 的单行公式缩放到高 100；
  再做全局 Otsu，输出黑底白字。
- 交叉测试（同一张真实照片）：
  - 我方模型 + 我方预处理：仍乱码/符号错；
  - seed7 + 同伴预处理：样例 001 输出与同伴 README 一致；
  - seed7 + 我方预处理：两张简单真实照片结构更接近；
  - 说明**模型差异是主要因素**，预处理是第二因素，而不是我方极性问题。

## 决策

1. 复制 checkpoint 到 `checkpoints/bttr/official-seed7/`，保留 `run_meta.json`、
   `curve.jsonl` 和 `PROVENANCE.md`；不覆盖 Phase 2 checkpoint。
2. 新增模型 ID `bttr_seed7`，作为 Web 第四个模型，worker 端口 8014；
   配置 `configs/bttr_seed7.yaml` 使用 `preprocess: partner`，复现同伴的
   二值化/尺度归一化。
3. 保持 `bttr`（我方 Phase 2）不变，用户可在同一张图上对比两个 BTTR。
4. 不把 seed7 的官方 test 指标混入本仓库结果表；标注为外部结果。

## 后果

- Web 同时有 4 个模型：我方 BTTR、同伴 BTTR seed7、Qwen 零样本、Qwen LoRA；
  识别请求上限改为 4。
- seed7 的官方 test 指标低于我方 CROHME 内部 val（不可直接比较），但真实照片
  上更接近公式；这说明“val 高”不等于“实拍泛化好”，也说明我方训练链路没有
  极性 bug，差异来自训练数据/轮数/seed/模型选择。
- 同伴模型仍受 BTTR 单行词表限制，矩阵/多行公式会失败；不能宣称通用 OCR。
- 若后续要公平比较，应统一同一 val/test 协议并重跑；当前只做 Web 对照。

## 备选方案

- **替换我方 checkpoint**：会破坏 Phase 2 历史结果和溯源，不采用。
- **把 seed7 作为独立模型**：保留对照，已采用。
- **只复制脚本不复制权重**：用户无法在 Web 测试，不采用。
