# Phase 4 — 相同 VLM 的 LoRA 监督微调

你是 VLM 微调负责人。读取 AGENTS、实验方案、SRS、Phase1 数据指纹、Phase3 冻结配置。完成 M3 的 LoRA SFT 及推理，不改变 M2 基础模型或主任务。仅使用 train/val；禁止读取最终测试结果进行选参。

## 任务

1. 检查 LLaMA-Factory 锁定版本的官方 Qwen3-VL LoRA 示例、`dataset_info.json` 与实际字段。使用 Phase1 ShareGPT 数据，确认 `<image>` 与 images 对应、assistant-only loss、模板/EOS、图像 token 数与标签无截断。生成 train/val/25% 配置，记录指纹；禁止框架随机再切分或将 test 注册为 train/eval。
2. 生成 `configs/vlm_lora.yaml`（实际可用参数而非臆造字段）：rank=16、alpha=32、dropout=.05、LR=1e-4、3 epochs、单卡 batch 1–2、梯度累积达到有效 batch 16、BF16、gradient checkpointing、cosine、warmup .03、seed=42、packing=false；冻结 vision tower 与 projector，LoRA 只在 LLM 线性层；核验实际 trainable names/params。cutoff_len 初始 2048，依据 train/val token 审计调整，禁止截断 gold。所有 OOM 改动记录且同步必要推理配置；QLoRA 仅作保底，需保持公平比较。
3. 先执行 16 样本/10–20 step smoke，检查 loss 非 NaN、GPU memory、保存/恢复、加载 adapter 后真实生成；再 64 样本过拟合验证数据/标签 mask。不要将小样本过拟合权重当正式模型。用真实吞吐估计训练成本，只有在授权 GPU 与预算内运行正式全 train；否则提供可复制的 `llamafactory-cli train <actual-config>` 命令与日志路径。
4. 每约 0.5–1 epoch 保存 checkpoint，并通过统一 val 生成评测选 Norm-EM 最佳模型（并列规则预先固定，如 val loss 更低/较早 checkpoint）；评测 loss 与生成指标区分。输出 train loss、val EM、实际训练时长/峰值显存/参数量/环境/数据及模型版本。P1 的 25% 数据微调另配置/目录，资源不足先保证 100%。
5. 实现 `qwen3vl_lora` adapter，使用同 base、processor、prompt、生成设置，加载 adapter 或经验证的合并权重。验证 M2 仍为未微调基础模型（共享进程需独占锁和 disable adapter 测试，必要时独立进程）。以相同 val 样本比较 M2/M3 的输出，不预设提升。
6. 明确 checkpoint、adapter 与配置路径，写恢复/加载说明。若框架不兼容，优先修复或使用 PEFT 实现等价 SFT，并记录变更；不得擅自改模型规模、混入外部数据或偷用 Uni-MuMER 权重。

## 验收

- 可执行训练 YAML、数据/模板验证证据、日志、adapter checkpoint（正式已运行才标完成）、统一 val 预测与模型选择记录、显存和耗时、Phase4 进度。报告所有未执行实验。
- M2/M3 同 base revision、相同推理配置、数据泄漏审计通过；两种 adapter 都能正确推理，不污染彼此；官方测试仍未参与模型选择。
