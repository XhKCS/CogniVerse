# CogniVerse

手写数学公式照片到可编辑 LaTeX 的完整课程项目：重新训练 **BTTR** 专用模型，使用同一 **Qwen3-VL-4B-Instruct** 基座构建 **零样本** 与 **LoRA 微调** 路线，并提供本地多模型 Web 工作台、统一评测脚本和可复现实验。

公开仓库：<https://github.com/XhKCS/CogniVerse>

主要结果（层 A Norm-EM，均在冻结协议下评测）：

| 数据集 | 规模 | M1 BTTR | M2 Qwen 零样本 | M3 Qwen LoRA |
| --- | ---: | ---: | ---: | ---: |
| E1 CROHME 官方测试 | 3,332 | 28.57% | 52.31% | **62.15%** |
| E2 受控实拍 | 490 | 16.73% | 62.45% | **83.67%** |
| E2-B 训练公式不相交实拍 | 210 | 17.62% | 60.00% | **73.33%** |

E4-25 探索性实验（从 7,951 条训练样本中取 1,988 条，训练 3 epoch / 189 步）在选中 epoch3 上的层 A 为 E1 60.08%、E2 78.37%、E2-B 71.43%。完整结果、指标口径和分析见 [技术报告](docs/report/CogniVerse_技术报告.pdf)（[Markdown](docs/report/report.md) · [LaTeX 源码](docs/report/latex/)）。

---

## 1. 快速开始：从空环境运行 Web 应用

以下命令均在仓库根目录执行。推荐环境：Linux x86_64、NVIDIA GPU（不启用 LoRA 时启动 M1 与零样本两个模型即可，显存压力更小；启用 LoRA 后三个主模型同时驻留约需 18–21 GiB，建议至少 24 GiB）、Python 3.12、Node.js 22.22.1、`git-lfs`、`uv` 和约 30 GB 可用磁盘。

### 1.1 克隆仓库（含 Git LFS 内部数据与权重）

仓库使用 Git LFS 发布 700 张真实手写照片、M1 与辅助 seed7 权重（seed7 仅用于离线附录对照，不进入 Web 主界面）；M3 与 E4-25 LoRA adapter 不随仓库分发，相关目录已列入 `.gitignore`：

```bash
git lfs install
git clone https://github.com/XhKCS/CogniVerse.git
cd CogniVerse
git lfs pull
```

### 1.2 安装 Python 环境

若系统尚无 `uv`，先安装并加入 `PATH`：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
```

同步四个独立环境（各自带 `uv.lock`，首次安装会下载 CUDA wheel，耗时较长）：

```bash
for profile in cv-bttr cv-vlm cv-eval cv-web; do
  uv sync --project "envs/$profile" --locked
done
```

- `cv-bttr`：BTTR 训练、BTTR 推理与评分。
- `cv-vlm`：Qwen3-VL 推理、LLaMA-Factory processor regularizer、PEFT 与 TRL（LoRA 微调/合并）。
- `cv-eval`：指标分析、绘图、测试与报告图表。
- `cv-web`：FastAPI + SQLite 后端。
- 前端 Node 22.22.1 由 `scripts/build_web.sh` 自动安装到项目内 `.cache/nvm`，无需修改系统 Node。

### 1.3 下载 Qwen3-VL-4B-Instruct 基座

公开模型不随仓库分发；下载固定 revision 到本地 snapshot（约 8.9 GB）：

```bash
REV=ebb281ec70b05090aa6165b016eac8ec08e71b17
MODEL_DIR=".cache/models/Qwen3-VL-4B-Instruct/$REV"
mkdir -p "$MODEL_DIR"
HF_HOME="$PWD/.cache/huggingface" HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=90 \
  uv tool run --cache-dir .cache/uv --from huggingface-hub==0.36.0 \
  hf download Qwen/Qwen3-VL-4B-Instruct --revision "$REV" --local-dir "$MODEL_DIR"
```

> 网络受限时可设置 `HF_ENDPOINT=https://hf-mirror.com`；目录名必须为锁定的 revision。

### 1.4 构建并启动 Web 工作台

```bash
scripts/build_web.sh
ENABLE_LORA=0 scripts/start_demo.sh
```

启动脚本会检查仓库内 M1 与 Qwen 基座，随后在 `127.0.0.1:8110` 启动前端/API，并在本机端口启动 M1 与 Qwen 零样本两个模型 worker；若已准备 LoRA adapter 并启用 LoRA，则额外启动 M3，共三个主模型 worker。由于 M3 adapter 不随仓库分发，按 `ENABLE_LORA=0` 启动时 LoRA 位在界面中显示为 unavailable。若已按 §3.3 训练得到 adapter，可指定 `LORA_ADAPTER` 与 `LORA_CONFIG` 并启用 LoRA（三个模型同时驻留约需 18–21 GiB 显存）：

```bash
ENABLE_LORA=1 \
LORA_ADAPTER="$PWD/checkpoints/qwen3vl_lora/repro-full" \
LORA_CONFIG="$PWD/configs/vlm_lora_repro.yaml" \
scripts/start_demo.sh
```

浏览器通过 SSH 端口转发访问（应用只绑定 localhost，不暴露公网）：

```bash
ssh -N -L 8110:127.0.0.1:8110 <用户名>@<服务器地址>
# 然后打开 http://127.0.0.1:8110
```

检查服务与停止：

```bash
curl -s http://127.0.0.1:8110/api/v1/health
curl -s http://127.0.0.1:8110/api/v1/models
scripts/stop_demo.sh
```

Web 使用说明见 [docs/runbook.md](docs/runbook.md) 与 [docs/report/web_app.md](docs/report/web_app.md)。

### 1.5 基本测试

```bash
PATH="$PWD/.cache/nvm/versions/node/v22.22.1/bin:$PATH" \
PYTHONPATH=src envs/cv-eval/.venv/bin/python -m pytest -q
```

---

## 2. 准备公开数据与上游代码

仓库已包含内部实拍数据与 M1/seed7 训练权重（seed7 仅用于离线附录对照）；M3 与 E4-25 adapter 不随仓库分发，可按 §3.3 训练同类 adapter。公开的 CROHME 数据、BTTR 上游代码和官方 SymLG 工具需按下述步骤获取，脚本会自动完成数据构建。

### 2.1 BTTR 上游代码

```bash
git clone https://github.com/Green-Wood/BTTR.git third_party/BTTR
git -C third_party/BTTR checkout 43cabd43a3447ed62900182826325bd8810b9238
```

### 2.2 CROHME 数据重建

`third_party/BTTR/data.zip` 随上游仓库提供；再下载官方 TrainINKML 子包并生成统一数据清单、canonical PNG 与 SFT 导出：

```bash
python3 scripts/fetch_crohme_writers.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python -m cogniverse.data.prepare
```

该命令生成 `data/processed/`、`data/manifests/`（train/val/test2014/test2016/test2019/train25）、`data/sft/` 与 `data/audit/`，并保留仓库已有的 `photo_test` 内部照片目录。

如只需复现存档的真实照片实验，仓库 LFS 已包含 `data/photo_test/`、`data/processed/images/photo_test/` 与 `data/manifests/photo_test.jsonl`，可跳过本节直接进入 E2/E2-B。

### 2.3 官方 SymLG 结构评测工具（可选，重算 SymLG 时需要）

主表与层 A/层 B 指标不依赖该工具；重算官方 SymLG ExpRate 时需准备：

```bash
# Ubuntu 依赖（其他发行版安装对应 pandoc 与 Perl XML::LibXML）
sudo apt-get update && sudo apt-get install -y pandoc libxml-libxml-perl

# 克隆 LgEval/msg_debug、获取 convert2symLG 并建立专用 Python 环境
scripts/setup_symlg_tools.sh
```

脚本会把 LgEval、msg_debug、`convert2symLG` 与依赖安装到 `.cache/phase1/official/`，不修改系统 Python 环境。

---

## 3. 复现训练与评测

以下命令均从仓库根目录运行，默认使用 GPU 0；若显卡被占用，先查看 `nvidia-smi`，不要终止其他用户进程。

### 3.1 数据与评测链路自检

```bash
scripts/check_env.sh
CV_PYTHON=envs/cv-bttr/.venv/bin/python scripts/check_env.sh --cuda \
  --output reports/env_audit.json
```

### 3.2 BTTR 训练

```bash
# 正式训练 30 epoch；输出到新目录以免覆盖仓库自带 M1
OUTPUT=checkpoints/bttr/repro-seed42 scripts/train_bttr.sh

# 恢复训练
OUTPUT=checkpoints/bttr/repro-seed42 scripts/train_bttr.sh --resume
```

> 若只需使用仓库自带 M1，可跳过训练；Web 与 E1/E2/E2-B 评测默认读取 `checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt`。

训练结束后可用统一 runner 在内部 val 上评测：

```bash
CKPT=checkpoints/bttr/repro-seed42/checkpoints/best-025-006786.ckpt
PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact "$CKPT" --config configs/bttr.yaml --device cuda:0 \
  --split val --purpose frozen_eval --output results/runs/repro-bttr-val
PYTHONPATH=src envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/repro-bttr-val --output results/runs/repro-bttr-val/scored \
  --node "$PWD/.cache/nvm/versions/node/v22.22.1/bin/node"
```

### 3.3 LoRA 训练与合并

`scripts/train_vlm_lora.py` 使用与项目一致的 P6 提示词和 LoRA 配方（r=16、α=32、dropout 0.05，只在语言模型 q/k/v/o/gate/up/down 投影上训练），可以直接训练新的 adapter：

```bash
# 在公开的全量 train 划分（7,951 条）上训练
CUDA_VISIBLE_DEVICES=0 envs/cv-vlm/.venv/bin/python scripts/train_vlm_lora.py \
  --train-manifest data/manifests/train.jsonl \
  --val-manifest data/manifests/val.jsonl \
  --prompt-config configs/vlm_lora.yaml \
  --output checkpoints/qwen3vl_lora/repro-full \
  --epochs 3 --bs 8 --accum 4 --lr 1e-4 --lora-r 16

# 训练 E4-25 的 25% 数据单臂（1,988 条）
CUDA_VISIBLE_DEVICES=0 envs/cv-vlm/.venv/bin/python scripts/train_vlm_lora.py \
  --train-manifest data/manifests/train25.jsonl \
  --val-manifest data/manifests/val.jsonl \
  --prompt-config configs/vlm_lora.yaml \
  --output checkpoints/qwen3vl_lora/repro-e4-25 \
  --epochs 3 --bs 8 --accum 4 --lr 1e-4 --lora-r 16
```

训练完成后将 LoRA adapter 合并成标准 Hugging Face 模型目录：

```bash
CUDA_VISIBLE_DEVICES=0 envs/cv-vlm/.venv/bin/python scripts/merge_lora_adapter.py \
  --model .cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17 \
  --adapter checkpoints/qwen3vl_lora/repro-full \
  --output checkpoints/qwen3vl_lora/repro-full-merged \
  --device cuda:0
```

公开仓库不再分发 M3 adapter（原位于 `checkpoints/qwen3vl_lora/phase4-cv-bundle/`，由组员按 8,194/441/200 随机划分训练）和 E4-25 adapter（原位于 `checkpoints/qwen3vl_lora/e4-25/`），这两个目录已加入 `.gitignore`。公开 train 划分（7,951 条）与 M3 原始随机划分不同，重新训练得到的 adapter 数值不保证与报告中的 M3 完全一致。若要评测刚训练的 adapter，使用通用配置 `configs/vlm_lora_repro.yaml`：

```bash
ADAPTER=checkpoints/qwen3vl_lora/repro-e4-25
PYTHONPATH=src envs/cv-vlm/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model qwen3vl_lora --config configs/vlm_lora_repro.yaml \
  --artifact .cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17 \
  --adapter "$ADAPTER" --device cuda:0 --split val --purpose frozen_eval \
  --output results/runs/repro-e4-val
PYTHONPATH=src envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/repro-e4-val --output results/runs/repro-e4-val/scored \
  --node "$PWD/.cache/nvm/versions/node/v22.22.1/bin/node"
```

若要让 Web 使用新 adapter，可指定配置与路径启动：

```bash
ENABLE_LORA=1 \
LORA_ADAPTER="$PWD/checkpoints/qwen3vl_lora/repro-e4-25" \
LORA_CONFIG="$PWD/configs/vlm_lora_repro.yaml" scripts/start_demo.sh
```

### 3.4 E1 官方测试（M1/M2/M3）

> 本节及 §3.5、§3.7 的默认 `MODELS` 包含 `qwen3vl_lora`（M3），需要本地已有 `checkpoints/qwen3vl_lora/phase4-cv-bundle/` adapter；该 adapter 不随公开仓库分发。若尚无该 adapter，可先按 §3.3 训练同类 adapter，或通过 `MODELS` 仅选择本地已有的模型。

```bash
CONFIRM=E1 scripts/run_phase5_e1.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/bootstrap_phase5.py
```

E1 默认评测 test2014/2016/2019 三个 split 与三个模型；可用 `SPLITS="test2014"`、`MODELS="qwen3vl_zero qwen3vl_lora"` 缩小范围。脚本仅使用冻结配置，已有评分结果会跳过。

### 3.5 E2 / E2-B 真实照片

仓库 LFS 已包含 700 张真实照片及对应清单：

```bash
CONFIRM=E2 scripts/run_phase5_e2.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2_photo_test.py

CONFIRM=E2B scripts/run_phase5_e2b.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2b_photo_test.py
```

### 3.6 E4-25 探索性实验

E4-25 的冻结输入（`train25`/`val` 清单）可由公开数据重建；E4-25 adapter 不随仓库分发。将本地已有的 `epoch1`、`epoch2`、`epoch3` adapter 放到 `checkpoints/qwen3vl_lora/e4-25/` 后，统一评测默认跑三个 epoch 的 val/E1/E2/E2-B：

```bash
CONFIRM=E4 scripts/run_phase5_e4.sh
```

如只需复核选中 epoch3 的测试集，可显式指定范围（仍会先检查 val）：

```bash
CONFIRM=E4 EPOCHS="3" DATASETS="val test2014 test2016 test2019 photo_test photo_test_210" \
  scripts/run_phase5_e4.sh
```

重新汇总各 epoch 与测试集结果（输出 `results/summary/e4_25_results.json` 与 `.csv`）：

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e4_25.py
```

### 3.7 E5 合成退化

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/calibrate_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/build_e5_degradation.py --n 200 --seed 42
CONFIRM=E5 scripts/run_phase5_e5.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e5_completeness.py
```

### 3.8 官方 SymLG 与补充分析

完成 `scripts/setup_symlg_tools.sh` 并生成对应预测后：

```bash
PYTHONPATH=src .cache/phase1/official/.venv/bin/python \
  scripts/evaluate_structural_exp_rate.py --jobs 8
PYTHONPATH=src .cache/phase1/official/.venv/bin/python \
  scripts/evaluate_e2_symlg.py
PYTHONPATH=src .cache/phase1/official/.venv/bin/python \
  scripts/evaluate_e2b_symlg.py
PYTHONPATH=src .cache/phase1/official/.venv/bin/python \
  scripts/evaluate_e4_symlg.py --epoch 3

PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_report_v2.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e3.py
```

### 3.9 重新生成报告图表与 PDF

```bash
MPLCONFIGDIR=.cache/matplotlib envs/cv-eval/.venv/bin/python \
  scripts/make_report_figures.py
envs/cv-eval/.venv/bin/python scripts/crop_report_web_figures.py
cd docs/report/latex
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

PDF 编译需要 TeX Live（含 XeLaTeX、ctex、booktabs、tabularx、tikz、gbt7714 等宏包）。更完整的环境要求、手动编译步骤与排障说明见 [docs/report/latex/RUNBOOK.md](docs/report/latex/RUNBOOK.md)。

---

## 4. 仓库数据与模型说明

- **随仓库 Git LFS 发布**：
  - `data/photo_test/`、`data/processed/images/photo_test/`、`data/manifests/photo_test.jsonl`：E2 的 490 张与 E2-B 的 210 张真实手写照片及清单；
  - `checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt`：M1 BTTR 权重；
  - `checkpoints/bttr/official-seed7/best.ckpt`：辅助 seed7 权重（仅用于离线附录对照，不进入 Web 主界面）。
- **不随仓库分发**：M3 adapter 目录 `checkpoints/qwen3vl_lora/phase4-cv-bundle/` 与 E4-25 adapter 目录 `checkpoints/qwen3vl_lora/e4-25/` 已加入 `.gitignore`；克隆者可按 §3.3 使用公开数据训练新的 LoRA adapter 并通过 `configs/vlm_lora_repro.yaml` 评测或在 Web 中加载。冻结的实验汇总仍在 `results/summary/` 与 `docs/report/` 中提供。
- **从公开来源获取**：CROHME/BTTR 数据（RIT/TC11 与 Green-Wood/BTTR）、Qwen3-VL-4B-Instruct（Hugging Face）。
- **运行产物**：`data/app/`（Web 数据库与上传图片）、`.cache/`（模型、工具链与缓存）、`results/runs/`（新生成的预测与评分）不进入版本库。

## 5. 目录结构

- `src/cogniverse/`：数据准备、模型封装、统一 runner/评分器、BTTR 训练与 worker。
- `scripts/`：数据构建、训练、评测、分析、图表与 Web 启动脚本。
- `configs/`：模型、预处理与 Web 运行配置。
- `envs/`：四个独立 Python 环境的 `pyproject.toml` / `uv.lock`。
- `app/`：FastAPI 后端与 React/TypeScript 前端。
- `results/summary/`：冻结汇总结果；`reports/`：实验记录与证据；`docs/`：设计文档、阶段记录与技术报告。

## 6. 文档索引

- 技术报告：[PDF](docs/report/CogniVerse_技术报告.pdf) · [Markdown](docs/report/report.md) · [LaTeX](docs/report/latex/README.md)
- 小组汇报：[PPT](docs/report/CogniVerse_小组汇报.pptx) · [逐页讲稿](docs/report/CogniVerse_小组汇报_讲稿.md)
- E4-25 整合与评测：[docs/e4/E4_25_integration_report.md](docs/e4/E4_25_integration_report.md)
- Web 部署与排障：[docs/runbook.md](docs/runbook.md)
- 指标定义：[docs/report/metrics.md](docs/report/metrics.md)
- 阶段记录：[docs/progress/phase1.md](docs/progress/phase1.md) · [phase2](docs/progress/phase2.md) · [phase3](docs/progress/phase3.md) · [phase4](docs/progress/phase4.md) · [phase5](docs/progress/phase5.md) · [phase6](docs/progress/phase6.md) · [phase7](docs/progress/phase7.md)
