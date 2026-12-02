# ADR 007：同伴 Phase 4 LoRA 包的整合方式

日期 2026-12-02。状态：已采用。补充 [ADR 003](003-vlm-processor-and-lora.md)、
[ADR 005](005-web-app-architecture.md)。

## 背景

组内另一位同学交付了 `CogniVerse_VLM_phase4_bundle.zip`，包含一个训练好的
Qwen3-VL-4B LoRA adapter、训练/推理/评测脚本、自己的数据划分、报告和静态结果页。
本仓库 Phase 3 已冻结四行零样本 prompt，并在内部 val 884 上得到 Norm-EM
53.28%。问题：该 adapter 能否直接作为 `qwen3vl_lora` 接入现有工作台？

## 决策

**接入为第三个 Web 模型，但不把它当作本仓库的受控 Phase 4 实验结果。**

1. **Adapter 原样复制，不覆盖原包。**
   - 复制到 `checkpoints/qwen3vl_lora/phase4-cv-bundle/`，保留 SHA
     `cff9e863…41e4`。
   - 只复制 adapter 权重和配置；不复制同伴 tokenizer/chat template，使用仓库
     已锁定的 base snapshot（两者 chat template 逐字节一致）。
   - 新增 `PROVENANCE.md`，记录来源、训练设置和不可比原因。

2. **LoRA 使用 artifact-native P6 prompt。**
   - P6 = 角色句 + 本仓库原四行 `vlm-zero-prompt-v1`。
   - 同伴的 adapter 是在 P6 上训练的；改用四行 prompt 会让推理偏离训练分布。
   - 接入时 `configs/vlm_lora.yaml` 使用 P6，零样本仍使用四行 prompt；2026-12-03
     用户要求统一，零样本也已切换为 P6，见 [ADR 009](009-zero-shot-p6.md)。
   - Phase 3 的 val884 53.28% 是旧 P4 的历史结果；统一 prompt 后没有重跑，不能
     把它当作 P6 的结果。

3. **数据划分不匹配，禁止用本仓库 val 884 评价该 adapter。**
   - 本仓库 val 884 的每一张图都出现在同伴的 train 8194、val 441 或
     prompt-dev 200 中（827 + 39 + 18 = 884）。
   - 同伴的官方 test 指标是外部结果；本仓库未运行官方 test，不能用它替代。
   - 公平的 Phase 4 需要按 Phase 1 的 train 7,951 / val 884 重训，或在冻结协议
     下重跑官方 test 并披露数据与 prompt 差异。

4. **运行时做最小校验。**
   - `registry.build_recognizer` 接受 adapter_config 中“模型目录名”形式的
     base path（同伴记录的是 `/data/liucong/.../Qwen3-VL-4B-Instruct`），但仍要求
     本地 snapshot 目录名等于锁定 revision。
   - 校验 LoRA rank/alpha 和 `adapter_sha256`；权重不符直接拒绝加载。
   - PEFT 0.18.1 可以加载 PEFT 0.21.0 保存的 adapter；未知新字段只 warning。
     当前实测 504 个张量、33.030M 参数全部映射。

5. **Web 集成沿用既有协议。**
   - 新增第三个 worker（`127.0.0.1:8013`）；
   - `/api/v1/models` 自动返回三个模型，前端无需改协议；
   - 识别请求上限从 2 个模型改为 3 个；
   - BTTR/零样本 worker、数据库 schema、笔记 API 不变。

## 后果

- 用户可以在 Web 中真实调用同伴的 LoRA adapter，做定性演示。
- 报告必须把同伴数字标为外部结果；本仓库内部 val 上不得声称 LoRA 提升。
- Web 三模型常驻需要约 18–20 GiB 显存；GPU 余量不足时只能启动两个模型。
- 2026-12-03 起零样本也使用 P6；P6/P4 的历史差异仍保留在 ADR 008 与 Phase 3
  记录中。后续若重训或重跑，需同步更新 ADR 009。
- 同伴的 `webviz` 和官方 test predictions 未纳入 `results/runs`，避免把外部
  运行混入本仓库实验记录。

## 后续

零样本 prompt 先在 ADR 008 中保留 P4；2026-12-03 用户明确要求统一为 P6，
现以 [ADR 009](009-zero-shot-p6.md) 为准。

## 备选方案

- **直接用四行 prompt 推理该 adapter**：协议一致，但偏离 adapter 训练分布，
  可能低估 adapter；不采用。
- **用本仓库 val 884 评价该 adapter**：严重泄漏（884/884 覆盖），不采用。
- **只存档不接入 Web**：浪费可运行的真实 adapter；课程演示需要三模型。
- **合并权重后当新基座**：体积更大、溯源更弱，且不解决 prompt/数据不可比问题。
