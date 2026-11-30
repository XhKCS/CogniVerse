# CogniVerse

《深度学习》课程第 8 题。把单张手写数学公式图像转写为可编辑 LaTeX，对比 **BTTR 重新训练**、**Qwen3-VL-4B-Instruct 零样本**和**同一 Qwen3-VL 的 LoRA SFT**。正式实验按 CROHME 2014/2016/2019 与独立纸面实拍分集报告，最终提交技术报告、可操作的网页和 10 分钟汇报材料。

当前完成 **Phase 1 数据与统一评测框架**。总体设计见 [实验方案](docs/specs/01_实验方案.md) 与 [系统需求](docs/specs/02_系统需求规格说明书.md)。Phase 0 的实际验证仍见 [Phase 0 记录](docs/progress/phase0.md)。

## Phase 1 数据与评测

CROHME 主数据指纹为 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`。内部 train / val 共有 7,951 / 884 张，train25 为 1,988 张，官方三个测试集保持 986 / 1,147 / 1,199 张。统一 runner 已在 A100 验证 BTTR、Qwen 零样本、Qwen LoRA 三路，运行范围为两张内部 val 图。 [数据契约](docs/data_contract.md) · [Phase 1 报告](docs/progress/phase1.md)

从已锁定的 [BTTR checkout](#源码及数据) 重建数据。从项目根目录执行，已生成且与冻结产物完全一致的数据可直接复核。

```bash
UV=${UV_BIN:-/home/cxh/.local/bin/uv}
"$UV" sync --project envs/cv-eval --cache-dir .cache/uv --locked
python3 scripts/fetch_crohme_writers.py
EVAL_PY=envs/cv-eval/.venv/bin/python
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR="$PWD/.cache/matplotlib"
"$EVAL_PY" -m cogniverse.data.prepare
"$EVAL_PY" -m cogniverse.data.audit
```

训练输入为 `data/manifests/train.jsonl` 与 `data/manifests/val.jsonl`。LoRA 的 `dataset_dir` 指向 `data/sft`，`media_dir` 指向 `data`，使用 `crohme_train`、`crohme_val`，25% 训练分支使用 `crohme_train25`。 [照片采集与标签复核模板](docs/data/photo_protocol.md)

离线评分与未来前端共享同一个 KaTeX 渲染模块。Node 位于项目自己的 nvm 目录，nvm 启用只作用于当前 shell。

```bash
export NVM_DIR="$PWD/.cache/nvm"
mkdir -p .cache
if [ ! -s "$NVM_DIR/nvm.sh" ]; then
  git clone --depth 1 --branch v0.40.4 https://github.com/nvm-sh/nvm.git "$NVM_DIR"
fi
. "$NVM_DIR/nvm.sh"
nvm install
nvm use
npm --prefix app/frontend ci --ignore-scripts --no-audit --no-fund --cache "$PWD/.cache/npm"
npm --prefix app/frontend test
PYTHONPATH=src "$EVAL_PY" -m pytest -q
```

下列命令使用已有的 Phase 0 smoke checkpoint 和 adapter 验证 Phase 1 的内部 val。选择已授权的 GPU 和新的输出目录。Phase 0 产物可从下方命令重建。

```bash
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=2
export HF_HOME="$PWD/.cache/huggingface" HF_HUB_OFFLINE=1
export PYTHONPATH=src:third_party/BTTR
RUN="$(mktemp -d "$PWD/.cache/phase1-run.XXXXXX")"
ID=crohme_officialtrain_MfrDB2852
MODEL_DIR=.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17
BTTR_CKPT=.cache/phase0/bttr-cuda-seed42/epoch=0-step=1.ckpt
LORA_DIR=.cache/phase0/qwen-lora-seed42

envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact "$BTTR_CKPT" --config configs/bttr.yaml --device cuda:0 \
  --split val --sample-id "$ID" --output "$RUN/bttr"

envs/cv-vlm/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model qwen3vl_zero --artifact "$MODEL_DIR" --config configs/vlm_zero.yaml --device cuda:0 \
  --split val --sample-id "$ID" --output "$RUN/qwen3vl_zero"

envs/cv-vlm/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model qwen3vl_lora --artifact "$MODEL_DIR" --adapter "$LORA_DIR" --config configs/vlm_zero.yaml \
  --device cuda:0 --split val --sample-id "$ID" --output "$RUN/qwen3vl_lora"

for model in bttr qwen3vl_zero qwen3vl_lora; do
  "$EVAL_PY" -m cogniverse.evaluation.runner score \
    --run "$RUN/$model" --output "$RUN/$model/scored"
done
```

重复 `--sample-id` 可以指定共同的小批样本。恢复相同 run 时重复原命令并追加 `--resume`。默认 smoke 范围仅用于内部数据。正式测试使用完整划分和冻结评测配置。

## 独立环境

在项目根目录执行。服务器使用 uv 0.12.15 与 CPython 3.12.14。每个环境都有独立的 `uv.lock` 和 `.venv`，依次同步可避免争抢相同 CUDA wheel 下载锁。

```bash
UV=${UV_BIN:-/home/cxh/.local/bin/uv}
for profile in cv-bttr cv-vlm cv-web; do
  "$UV" sync --project "envs/$profile" --cache-dir .cache/uv --locked || break
done
```

- `cv-bttr` 主运行依赖为 PyTorch 2.8.0+cu128、torchvision 0.23.0+cu128、Lightning 2.5.5。
- `cv-vlm` 使用相同 CUDA wheel，另固定 Transformers 4.57.6、PEFT 0.18.1、Accelerate 1.11.0 和 LLaMA-Factory 指定提交。
- `cv-web` 保留独立的 FastAPI 运行环境。Web 目录和应用配置供后续阶段使用。

## 源码及数据

上游版本和数据许可见 [来源清单](third_party/README.md)。在无 BTTR checkout 的工作区，执行下列命令重建课程数据源与模型代码。

```bash
git clone --depth 1 https://github.com/Green-Wood/BTTR.git third_party/BTTR
test "$(git -C third_party/BTTR rev-parse HEAD)" = 43cabd43a3447ed62900182826325bd8810b9238 && \
PYTHONPATH=src python3 -m cogniverse.phase0.archive --output reports/phase0/bttr_archive.json
```

Phase 1 使用校验过的 `third_party/BTTR/data.zip`。保留原始 ZIP，派生图像、manifest 和 SFT 数据分别位于 `data/processed`、`data/manifests`、`data/sft`。目录可用以下命令创建。

```bash
mkdir -p data/{raw,processed,manifests,sft} checkpoints results/{runs,summary}
```

## Phase 0 模型产物重建

下面的 GPU 命令只对已授权且显存足够的单卡运行。CPU 检查可随时执行。按需给每次 smoke 选择新的工作目录，保留本地输出。

```bash
scripts/check_env.sh
GPU_ID=0
CUDA_VISIBLE_DEVICES="$GPU_ID" CV_PYTHON=envs/cv-bttr/.venv/bin/python \
  scripts/check_env.sh --cuda --output reports/env_audit.json

mkdir -p .cache
BTTR_WORK="$(mktemp -d "$PWD/.cache/phase0-bttr.XXXXXX")"
PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python \
  -m cogniverse.phase0.bttr_smoke --device cpu --work-dir "$BTTR_WORK/cpu" \
  --report "$BTTR_WORK/cpu.json"
CUDA_VISIBLE_DEVICES="$GPU_ID" PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python \
  -m cogniverse.phase0.bttr_smoke --device cuda --work-dir "$BTTR_WORK/cuda" \
  --report "$BTTR_WORK/cuda.json"
```

VLM 使用本地 snapshot。已获授权且本机缺失权重时，可运行下列固定 revision 的下载命令，官方 BF16 权重约 8.9 GB。已有完整目录时直接设定 `MODEL_DIR`，目录名为锁定的 revision。

```bash
REV=ebb281ec70b05090aa6165b016eac8ec08e71b17
MODEL_DIR="$PWD/.cache/models/Qwen3-VL-4B-Instruct/$REV"
export HF_HOME="$PWD/.cache/huggingface"
UV_TOOL_DIR="$PWD/.cache/uv-tools" HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=90 \
  "$UV" tool run --cache-dir .cache/uv --from huggingface-hub==0.36.0 \
  hf download Qwen/Qwen3-VL-4B-Instruct --revision "$REV" --local-dir "$MODEL_DIR"
```

在同一卡串行执行零样本、最多 2 步的 LoRA smoke 和重载 adapter。样本只从 ZIP 的 `train/` 取用，smoke 的留出样本与正式 Phase 1 划分独立。

```bash
mkdir -p .cache
VLM_PY=envs/cv-vlm/.venv/bin/python
VLM_WORK="$(mktemp -d "$PWD/.cache/phase0-vlm.XXXXXX")"
export HF_HUB_OFFLINE=1 PYTHONPATH=src CUDA_VISIBLE_DEVICES="$GPU_ID"
"$VLM_PY" -m cogniverse.phase0.vlm_smoke prepare --work-dir "$VLM_WORK/data"
"$VLM_PY" -m cogniverse.phase0.vlm_smoke zero --model-dir "$MODEL_DIR" \
  --work-dir "$VLM_WORK/data" --report "$VLM_WORK/zero.json"
"$VLM_PY" -m cogniverse.phase0.vlm_smoke lora --model-dir "$MODEL_DIR" \
  --work-dir "$VLM_WORK/data" --adapter-dir "$VLM_WORK/adapter" --report "$VLM_WORK/lora.json"
"$VLM_PY" -m cogniverse.phase0.vlm_smoke adapter --model-dir "$MODEL_DIR" \
  --work-dir "$VLM_WORK/data" --adapter-dir "$VLM_WORK/adapter" --report "$VLM_WORK/adapter.json"
```

## 仓库结构

- `src/cogniverse/phase0/` 与 `scripts/` 提供审计和验证入口。
- `configs/`、`envs/` 和 `third_party/` 记录模型与应用配置、环境锁及上游来源。
- `reports/` 保存环境检查和阶段运行证据。`results/` 用于未来正式实验。
- `docs/decisions/`、`docs/progress/`、`docs/report/` 分别记录项目决策、阶段结果与报告素材。
