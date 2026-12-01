# CogniVerse Phase 2 交接｜BTTR 基线复现

更新于 2026-11-30（Asia/Shanghai）。本交接基于项目提交 `6ebe54d`（`update: phase 1`）及服务器上的本地数据、环境和 checkpoint。新会话可直接粘贴 [启动提示词](../specs/prompts/Phase2_新会话启动提示词.txt)。[Phase 2 原始任务](../specs/prompts/Phase2_BTTR基线复现.md) 定义本阶段范围和验收。

## 从哪里开始

| 项目 | 当前状态 |
| --- | --- |
| 项目根目录 | `/data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse` |
| BTTR 上游 | `third_party/BTTR/`，官方 commit `43cabd43a3447ed62900182826325bd8810b9238`，盘点时 checkout 干净。许可证副本为 `third_party/BTTR.LICENSE`。 |
| 冻结数据 | `data/dataset_fingerprint.json`，数据指纹 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`。主训练 7,951 张，内部验证 884 张。两个 manifest 为 `data/manifests/{train,val}.jsonl`。 |
| 训练环境 | `envs/cv-bttr/.venv/bin/python`。CPython 3.12.14、PyTorch 2.8.0+cu128、torchvision 0.23.0+cu128、Lightning 2.5.5。通过 uv lock 重建。 |
| 评测环境 | `envs/cv-eval/.venv/bin/python`。KaTeX 0.19.1 与项目 nvm Node 22.22.1 已验证，Node 直接路径为 `.cache/nvm/versions/node/v22.22.1/bin/node`。 |
| GPU | 两张 A100 80GB PCIe。交接盘点时 GPU 0 空闲 81,154 MiB，GPU 1 空闲 6,695 MiB，以新会话的即时读数为准。已有 GPU 0 短时验证许可，正式训练的运行预算须由 cxh 另行明确。 |

阅读顺序为 [AGENTS.md](../../AGENTS.md)、[实验方案](../specs/01_实验方案.md) 的数据、BTTR 和评价章节、[SRS](../specs/02_系统需求规格说明书.md)、[Phase 2 原始任务](../specs/prompts/Phase2_BTTR基线复现.md)、[Phase 0 记录](phase0.md)、[Phase 1 记录](phase1.md)、[数据契约](../data_contract.md) 和 [BTTR 兼容 ADR](../decisions/002-bttr-compatibility.md)。

## 已有证据与可复用代码

- **旧 CLI 的兼容路径已实测。** 上游 `train.py` 导入旧 Lightning CLI，`test.py` 使用旧的 GPU 参数和 `test_epoch_end`。项目 Phase 0 通过现代 `Trainer.fit` 加载原版模型，在 CPU 和 A100 完成一步前向、反向、更新、checkpoint 保存重载和双向 beam 解码。[Phase 0 GPU 训练证据](../../reports/phase0/bttr_cuda.json) · [旧 CLI 日志](../../reports/phase0/bttr_upstream_cli.log)
- **统一推理和评测已可用。** `src/cogniverse/models/bttr.py` 使用原版模型、正确极性和 bool mask。`src/cogniverse/evaluation/runner.py` 支持 `run` 与 `score`，输出 `run_meta.json`、`predictions.jsonl` 和评分结果。Phase 1 在真实 GPU 做过单样本、同两条内部 val 的批量推理和预测续跑。短 smoke 的 `beam=3`、`max_len=16` 使两条 BTTR 预测截断，已保存为失败。[BTTR 评测日志](../../reports/phase1/gpu-bttr-score.log) · [预测续跑日志](../../reports/phase1/gpu-resume.log)
- **本地 smoke checkpoint** 位于 `.cache/phase0/bttr-cuda-seed42/epoch=0-step=1.ckpt`，仅供回归检查。Phase 2 基线从随机初始化重训，数据、配置和新的 checkpoint 独立记录。Phase 1 在验证的是预测续跑，Phase 2 仍需验证训练状态恢复。
- **直接复用的接入点** 包括 `src/cogniverse/phase0/bttr_smoke.py` 的 Lightning 兼容封装、`src/cogniverse/data/manifest.py` 的 `frozen_manifest()` 和 `load_image()`、`src/cogniverse/common/latex.py` 的 `latex-v1` 规范化、以及 `configs/bttr.yaml`。新的训练 checkpoint 应可继续由已验证的 BTTR adapter 加载。

`data/`、`third_party/BTTR/`、`.venv/`、`.cache/` 和模型权重为本地资产。换 checkout 或服务器后，按 [README](../../README.md) 核对和重建缺失项。已有完整数据应先核对指纹和内容。保留 Phase 0/1 的缓存与证据。

## 数据适配要点

- 训练、过拟合和模型选择仅引用冻结的内部 train/val。上游 `CROHMEDatamodule.setup("fit")` 会用 `test_year` 源做验证，Phase 2 接入新的 manifest 数据层。三个官方年度测试及 `photo_test` 留给冻结后的独立评测，本阶段也不运行这些集的推理。
- 图片路径相对 `data/`。canonical PNG 保持原裁剪尺寸，是白底黑字。模型输入按现有 adapter 转为灰度亮字，再做零填充和 bool mask，`True` 表示 padding。保留长宽比，任何 resize、分桶或像素预算应明确记录。上游验证的 beam 解码是单样本语义。采用大于 1 的 val batch 时，应逐样本解码并核对覆盖。
- BTTR 训练目标来自 `latex_raw.split()`，使用锁定的上游 `bttr/datamodule/dictionary.txt`。评测使用同一 `latex-v1` 规范化规则与 `latex_target`，保留原始预测。上游词表的联合数据来源仍需核对，报告已知事实与溯源限制。训练集和验证集的 OOV 均为 0，禁止借官方测试标签扩表。将来评估 OOV 样本时保留原 ID 和失败记录。
- 交接时对冻结 train/val 额外做了只读盘点，原始最长标签分别有 96 与 75 个上游 token。**train 和 val 各有一张图超过旧代码的 320,000 像素门槛**，最大面积分别为 330,240 和 367,647。旧 `data_iterator` 会略过超限图，应在新入口显式处理，优先验证单样本 batch 可否保留原图。验收记录纳入、异常与覆盖数，验证指标按预定样本计分。
- 原始数据许可、样本重复核查、train25 与正式结构评测的状态均已记录。结构工具仅通过合成夹具，本阶段选模用项目 Norm-EM，三年结构真值图映射和覆盖仍待后续。[数据契约](../data_contract.md) · [数据审计](../../reports/data_audit.json)

## 推荐执行顺序

1. **工作区和硬件预检。** 先检查 Git 状态、两个工作树、GPU 显存和磁盘。确认锁定版本、清单和指纹。使用指定的 GPU 0，进程内逻辑设备是 `cuda:0`。使用项目环境，保留系统 Node、驱动、CUDA、全局代理和其他进程。只有依赖缺失时才用 `uv sync --locked` 或 README 重建项目本地资产。
2. **实现数据和训练入口。** 优先复用 `bttr/model/`、`bttr/lit_bttr.py` 与 `bttr/utils.py`，建立可配置的单卡训练、checkpoint、resume 和推理路径。检查 L2R/R2L 目标的起止符和顺序、mask、交叉评分和 loss。上游为 Adadelta（lr 1.0、eps 1e-6、weight decay 1e-4）与 ReduceLROnPlateau（factor 0.1、mode max）。改用项目 Norm-EM 时同步调整 checkpoint、调度器及早停监控，并验证监控值在相应验证 epoch 生成。上游四卡和大小自适应批次只是参考，记录单卡真实 batch 数、梯度累积和每次更新有效样本数。
3. **真实 CUDA 闭环。** 在 GPU 0 先做小批 forward/backward，检查有限 loss 和有效更新，再对从内部 train 确定性抽取的 32–64 样本做限时过拟合。记录 ID、seed、配置、loss 曲线、代表性解码和实际停止原因。用独立内部 val 验证数据、指标和 checkpoint。以短 run 实测训练 resume 恢复 epoch、global step、optimizer 和 scheduler 状态，区分供恢复的 last 与供推理的 best。保留少量 CPU 的 checkpoint 加载或推理兼容检查。
4. **按授权决定正式任务。** 完成小样本后，记录代表性步时、峰值显存、验证和保存开销及剩余步数估计。若授权覆盖正式训练，遵守预算，保存曲线、last/best checkpoint、内部 val 的完整预测和配置摘要，并继续跟踪到本次授权的目标。若授权不足，将正式训练记为 `NOT_RUN`，交付已验证的训练命令、预算估计、tmux 与日志监控命令。遇到长作业依赖或硬件阻塞时，保留日志并先完成独立工作。
5. **证据和交付。** 更新 `configs/bttr.yaml`、README、`docs/progress/phase2.md` 和必要 ADR。写 `docs/report/bttr_method.md`，把 DenseNet CNN、Transformer、双向训练与 beam、损失和调度对应到实际源码。公布实际执行的命令、退出码、实测数据、artifact 路径、仍待完成项，以及后续使用 checkpoint 的命令。正式复现状态由真实训练和验证证据决定。兼容问题持续两天时，先隔离 Lightning glue 错误，然后考虑复用原版 BTTR 的最小 PyTorch loop；仍阻塞时报告现状，CoMER 等替代方案须先获课程方批准。

## 已存在的命令

在项目根目录执行。CUDA 检查和 smoke 推理只在已授权且可用的 GPU 0 上运行。命令中的 BTTR checkpoint 是Phase 0 回归资产。

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
git status --short --branch
git -C third_party/BTTR rev-parse HEAD
nvidia-smi --query-gpu=index,name,compute_cap,driver_version,memory.free,utilization.gpu --format=csv
df -h .

OPENBLAS_NUM_THREADS=1 PYTHONPATH=src envs/cv-eval/.venv/bin/python \
  -m cogniverse.data.audit

CUDA_VISIBLE_DEVICES=0 CV_PYTHON=envs/cv-bttr/.venv/bin/python scripts/check_env.sh --cuda

RUN="$(mktemp -d "$PWD/.cache/phase2-preflight.XXXXXX")"
CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=2 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --device cuda:0 --split val --sample-id crohme_officialtrain_MfrDB2852 \
  --config .cache/phase1/bttr-smoke.yaml \
  --artifact .cache/phase0/bttr-cuda-seed42/epoch=0-step=1.ckpt --output "$RUN/bttr"

CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run "$RUN/bttr" --output "$RUN/bttr/scored"
```

Phase 2 正式训练入口与恢复命令由接手会话实现并验证。上面的回归命令可先定位当前环境、数据及 adapter 的功能状态。
