# ADR 001｜独立环境、上游版本和阶段入口

日期 2026-11-30 · 状态 已采用

- 在 `envs/cv-bttr`、`envs/cv-vlm`、`envs/cv-web` 使用独立 uv 项目，各有 Python 3.12.14、`pyproject.toml`、`uv.lock` 和本地 `.venv`。安装使用 `uv sync --locked`。Linux x86_64 的两个模型环境固定 CUDA 12.8 的 PyTorch wheel，服务环境只包含 Web 依赖。锁定方式与安装入口见 [README](../../README.md)。
- 服务器默认 Python 3.10，当前 LLaMA-Factory 要求 Python ≥3.11。选择已有的 uv 管理 3.12.14。GPU 由启动命令显式设置 `CUDA_VISIBLE_DEVICES`，PyTorch 在进程内使用逻辑设备 0。系统驱动报告的 CUDA 上限、本地 toolkit、wheel runtime 分别记录。
- 上游 checkout 独立保存在 `third_party/`。许可证和 commit 见 [来源清单](../../third_party/README.md)。Phase 1 的主数据源使用已校验的 BTTR 预处理 ZIP。官方原始轨迹可用于样本溯源与结构标签核对。
- 项目 CLI 采用仓库根目录 `PYTHONPATH=src python -m cogniverse.<模块>`。本阶段的可执行命令均在 `cogniverse.phase0` 中，Phase 1 将提供 canonical 数据转换与评测入口。
- Web 先保留 FastAPI/React 的物理目录和配置模板。服务器系统 Node 12 后续需独立更新到与选定工具链兼容的版本，由 Web 阶段锁定。
