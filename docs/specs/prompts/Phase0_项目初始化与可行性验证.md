# Phase 0 — 项目初始化、需求调研与环境可行性验证

你是负责 CogniVerse 的资深深度学习工程师和实验复现工程师。请读取 `AGENTS.md`、实验方案、SRS、课程 PDF（若仓库内有），检查当前工作区，完成 Phase0。当前只做项目骨架、上游调查与小规模可行性验证，不启动未经批准的全量训练，不开发完整网页。

## 任务

1. 检查 git status、现有代码及文档，建立或补齐 SRS 约定的目录结构、README、配置模板、gitignore、环境锁定方式、进度记录、ADR。不要覆盖有价值的既有文件。为后续 CLI 确定统一入口（例如 `python -m cogniverse.data.prepare`），命令以实际实现为准。
2. 只读诊断服务器：`nvidia-smi`、GPU 型号/计算能力/空闲显存、驱动、磁盘、Python、Conda、已有模型缓存及可用网络。输出 `reports/env_audit.json` 或等价文档。区分 CUDA driver 能力、torch wheel runtime 和本地 toolkit。检测 BF16、CUDA tensor 小计算；环境独立 `cv-bttr`/`cv-vlm`/`cv-web`。不自动修改 VPN、系统 CUDA、驱动或他人进程。无 GPU 时保留 CPU 单测及待执行命令。
3. 核查并锁定 BTTR 官方仓库 https://github.com/Green-Wood/BTTR（记录 commit、许可证、数据包、train.py/test.py/config.yaml、datamodule 实际路径与验证集来源），重点检查 `test_year`、checkpoint selection、数据包实际结构、老版 Lightning 依赖。记录需迁移的 API，优先上游架构不变；不得编造具体 pickle 格式或样本数量。
4. 核查 Qwen/Qwen3-VL-4B-Instruct 模型卡及当前 LLaMA-Factory 官方 `examples/train_lora/qwen3vl_lora_sft.yaml`、数据格式；锁定模型与框架 revision，确认 processor、图像 token、BF16 支持、LoRA 冻结字段；优先复用现有缓存，不自动下载超大数据。模型可用时做 1–3 张样本的真实 zero-shot 推理，记录原始输出、显存、时延；可用少量训练样本做 1–10 step LoRA smoke，记录 loss/日志，明确非正式实验。
5. BTTR 若数据与环境可用，验证小 batch 前向/反向和 decode；若不支持现代 GPU，则先完成兼容性定位和最小补丁，不能把官方测试集作为临时训练。仅用 train/val smoke，测试集未冻结前不执行。记录实际失败原因及两天内替代计划（兼容迁移→CoMER 同系 baseline 需确认）。
6. 整理需求与相关产品调研的初稿 `docs/report/background_research.md`：2–3 个实际产品，带官网/论文来源、是否支持手写、导出、运行方式与不足；列 BTTR、CROHME、Uni-MuMER 真实文献链接。无法联网核实的内容标待确认，不伪造引用。

## 交付与验收

- 项目骨架、README 初稿、依赖环境方案与诊断脚本、上游来源/版本清单、环境检查报告、风险列表、阶段记录 `docs/progress/phase0.md`。
- 至少真实验证 CUDA 可计算（若硬件可访问）、两模型或其最小训练/推理入口的可行性；每项标 PASS/FAIL/BLOCKED/NOT_RUN。用实际命令和日志证明，若阻塞说明需要用户提供的模型路径、GPU ID 或网络/安装权限；不要宣称全部通过。
- 输出下一阶段需要的源数据位置及确定性命令，不自动进入 Phase1。
