# Phase 2 — BTTR 专用深度学习基线复现

你是 BTTR 复现负责人。先读 AGENTS、实验方案、SRS、Phase0/1 记录、官方代码与数据审计。只推进 BTTR，不执行最终测试集、不替换主模型。

## 任务

1. 理解上游 CNN、Transformer 双向训练、解码/beam search、损失函数、优化器与 LR 调度；形成 `docs/report/bttr_method.md`（原理与实际代码模块对应，不编造层数）。保留 commit/许可证/patch；优先采用原始模型及训练逻辑，记录兼容迁移（Trainer、callbacks、checkpoint、scheduler、mask 等）。
2. 将 data module 适配冻结 train/val manifest，检查原模型词表、极性、resize、padding、labels/token、L2R/R2L 和 decode；保留原始 LaTeX 与统一输出规范的区别。确保 `test_year` 官方集未用于 fit/validation/checkpoint selection。若词表来源涉及测试信息，解释并修正或报告限制，处理 OOV 但不得丢弃测试样本。
3. 写可配置训练、resume 和推理入口、单 GPU 配置；不把旧版四卡 batch、LR 无解释地照搬。基线参数优先保留原值；根据单卡资源调整并记录有效 batch。先小 batch forward/backward，再 32–64 个 train 样本过拟合，记录 loss 曲线和真实解码样例；验证 train/val pipeline。
4. 在用户指定 GPU 与明确授权的运行预算内开展正式训练；否则产出可执行命令并标 NOT_RUN。用 val normalized exact 或明确预注册的等价口径选 checkpoint，定期保存、记录时间/显存、早停、断点恢复。给出实测吞吐与剩余步数估计，不保证达到论文数值。若需要较长训练，提供 tmux/日志监控命令供用户运行，不假装后台训练。
5. 实现 BTTR adapter，使用验证集小样本接入 Phase1 runner，记录真实 raw_output/latex_pred/error_code/latency；检查 checkpoint 加载、输出恢复、CPU/GPU 模式、失败处理。CLI/API 不混用虚假模型。

## 验收

- `configs/bttr.yaml`、上游版本与迁移记录、训练/推理脚本、loss/val 曲线、可用 checkpoint（若正式训练已运行）、val 预测及 run_meta、方法文档、Phase2 进度。
- 提供实际运行命令与结果；仅 smoke 通过不能标正式基线复现完成。若 BTTR 持续阻塞，说明原因、两种补救路径与是否需老师批准替代模型；不得默默使用下载权重或不同架构冒充 BTTR 重训。
