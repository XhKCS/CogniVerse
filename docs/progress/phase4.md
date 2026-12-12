# Phase 4｜同伴 LoRA 成果分析与整合

日期 2026-12-02（Asia/Shanghai）。范围：读取组内另一位同学的
`CogniVerse_VLM_phase4_bundle.zip`（解压为 `cv_bundle/`），判断它与本仓库的
兼容性，并把可用的 LoRA adapter 接入本地 Web 工作台。**没有重新训练**，也没有
把同伴的官方测试数字当作本仓库运行结果。

## 1. 交付包内容

| 内容 | 说明 |
| --- | --- |
| `cv_bundle/model/adapter_model.safetensors` | LoRA adapter，127 MiB；SHA256 `cff9e863…41e4` |
| `cv_bundle/model/adapter_config.json` | PEFT LoRA，r=16、alpha=32、dropout=0.05，只注入 `language_model` 的 q/k/v/o/gate/up/down |
| `cv_bundle/model/tokenizer.json` 等 | 基座 tokenizer/chat template 的副本；与仓库 base snapshot 的 chat template 逐字节一致，未复制 |
| `cv_bundle/scripts/` | 训练、推理、评测、数据处理、团队格式转换脚本 |
| `cv_bundle/manifests/` | 同伴自己的 train 8194 / val 441 / dev_prompt 200 和三个官方 test 清单 |
| `cv_bundle/reports/eval_json/` | 零样本与微调的评测明细（含分桶和错误样本） |
| `cv_bundle/docs/` | 零样本评测报告、微调评测报告、执行规划、实验日志 |
| `cv_bundle/webviz/` | 自包含静态结果浏览页；缺 3332 张原图，公式本身可渲染 |

同伴报告的全量结果（**外部结果，不是本仓库运行**）：

- 官方 test 2014/2016/2019 合计 3332 条：LoRA ExpRate 61.7%，团队 `latex-v1`
  Norm-EM 61.6%；零样本 ExpRate 56.8%，Norm-EM 51.2%。
- 训练用 CROHME train 8194 / val 441（seed 42，5%），val441 ExpRate 76.9%
  选 epoch3。
- 训练栈：Python 3.11、torch 2.9.1、transformers 5.17.0、peft 0.21.0、
  trl 1.14.0，单卡 A10 24 GB，约 75 分钟。

这些数字的原始报告、评测 JSON 已复制到
[`docs/report/phase4_vlm_slice/`](../report/phase4_vlm_slice/) 和
[`reports/phase4/eval_json/`](../../reports/phase4/eval_json/)，保留来源标注。

## 2. 能否直接整合：结论

**可以作为第三个模型接入 Web 演示；不能作为与本仓库 Phase 3 直接对比的 Phase 4
正式结果。** 直接阻碍公平对比的有三点。

### 2.1 Prompt 历史差异（2026-12-03 起已统一）

Phase 3 原来冻结的是四行 `vlm-zero-prompt-v1`：

```text
Transcribe the handwritten mathematical expression in the image into LaTeX.
...
```

同伴的 adapter 训练用的是 P6，在四行前加了一句角色指令：

```text
You are an expert in handwritten mathematical formula recognition, outputting only standard LaTeX.
Transcribe the handwritten mathematical expression in the image into LaTeX.
...
```

2026-12-03 用户要求零样本也使用 P6；现在 `configs/vlm_zero.yaml`、
`configs/vlm_shared.yaml` 与 `configs/vlm_lora.yaml` 的 prompt 文本一致，
都是 `chosen_prompt.txt`。但这只统一了当前配置，**没有重跑 Phase 3**：val884
53.28% 仍是旧 P4 的历史结果，所以当前 P6 零样本的正式指标仍是 `NOT_RUN`。
早期整合选择 **artifact-native P6** 的原因和后续切换见
[ADR 007](../decisions/007-phase4-lora-bundle-integration.md) 与
[ADR 009](../decisions/009-zero-shot-p6.md)。

### 2.2 数据划分不同，且本仓库内部 val 已被覆盖

本仓库 Phase 1：train 7,951 / val 884。同伴：train 8,194 / val 441 /
prompt-dev 200。按图像名归一化后统计：

| 交集 | 数量 |
| --- | ---: |
| 本仓库 val 884 ∩ 同伴 train 8,194 | 827 |
| 本仓库 val 884 ∩ 同伴 val 441 | 39 |
| 本仓库 val 884 ∩ 同伴 dev_prompt 200 | 18 |
| 三者合计 | **884 / 884** |

也就是说，本仓库的每一张内部 val 图都出现在同伴的训练、验证或 prompt 选择池中。
用本仓库 val 884 评价该 adapter 会泄漏，不能与 Phase 3 的 53.28% 直接比较。

### 2.3 Prompt 原文与位置

两个 prompt 都是**纯文本 user 消息**，不是 system prompt；图像在前，文本在后，
由 `src/cogniverse/models/qwen.py:50-62` 的 `encode_inference` 读取
`config["prompt"]` 并拼接。

2026-12-03 起，零样本与 LoRA **都使用 P6**。P6 定义在
[`configs/vlm_zero.yaml`](../../configs/vlm_zero.yaml) 和
[`configs/vlm_lora.yaml`](../../configs/vlm_lora.yaml)，原文与
`cv_bundle/prompts/chosen_prompt.txt` 完全一致：

```text
You are an expert in handwritten mathematical formula recognition, outputting only standard LaTeX.
Transcribe the handwritten mathematical expression in the image into LaTeX.
Preserve all symbols and mathematical structures exactly as written.
Do not solve, simplify, correct, or add content.
Return only the LaTeX expression, without Markdown or explanations.
```

历史：Phase 3 原来使用四行 P4（没有第一句角色说明），val884 的 53.28% 是 P4
的结果。切换后没有重跑 val884，详见 [ADR 009](../decisions/009-zero-shot-p6.md)。

### 2.4 零样本 prompt 已切换为 P6（用户决定）

最初基于下面的 16 条配对 smoke，本仓库决定保留 P4；2026-12-03 用户明确要求
统一为 P6，因此现在零样本配置已改为 P6。这个 smoke 仍作为历史证据保留：

- base 模型、无 adapter、同 base revision、同预处理
- `cv_bundle/dev_prompt` 中按长度分层抽 16 条（1–75 token）
- greedy、`max_new_tokens=96`、CPU BF16（GPU 当时被三模型 demo 占满）
- 用本仓库 `latex-v1` 规范化后比较 exact match

同伴称 P6 在其 dev200 prompt 实验中胜出，但交付包**没有** `results.json` 或
完整对比表，只有结论，无法复核具体增益。本仓库补做了一个可控的小样本配对：

- base 模型、无 adapter、同 base revision、同预处理
- `cv_bundle/dev_prompt` 中按长度分层抽 16 条（1–75 token）
- greedy、`max_new_tokens=96`、CPU BF16（GPU 当时被三模型 demo 占满）
- 用本仓库 `latex-v1` 规范化后比较 exact match

结果：

| 指标 | P4 | P6 |
| --- | ---: | ---: |
| normalized exact | 9/16 | 9/16 |
| 仅 P4 正确 | 0 | — |
| 仅 P6 正确 | — | 0 |
| 两者都对 | 9 | 9 |
| 两者都错 | 7 | 7 |

13/16 条原始输出完全相同；P6 在 2 条上少了 `$...$` 包裹（规范化本来就会去掉，
指标不变）；另 1 条长样本把 `P` 写成 `p`，两种 prompt 都判错。规范化后 15/16
相同，exact 9/9；没有出现“P6 对、P4 错”的样本。这个 smoke 不是官方 benchmark，
也没有显示 P6 的统计优势；本次切换是用户要求的产品一致性决定，不是 smoke 的
统计结论。

**重要后果**：Phase 3 的 val884 53.28% 对应旧 P4 配置；切换后未重跑，报告里不能
把 53.28% 说成当前 P6 配置的结果。P6 的正式指标需要按 Phase 3 协议重跑。

已执行的切换：

- `configs/vlm_zero.yaml` 与 `configs/vlm_shared.yaml` 改为 P6；
  `prompt_version=vlm-zero-prompt-v2-p6`。
- 单元测试确认 `zero prompt == lora prompt == cv_bundle/chosen_prompt.txt`。
- 重启了 8012 的零样本 worker，`/health` 返回 `ready`。
- 重启后三模型 E2E 仍为 `completed`；该样本上零样本原始输出仍带 `$$` 包裹，
  说明 P6 不是格式保证，后端 `analyze_latex` 仍会去包裹。证据
  [`reports/phase4/e2e-p6-zero.json`](../../reports/phase4/e2e-p6-zero.json)。
- 用 A/B 中有区分度的 `65_daniel` 验证：P4 曾输出带 `$` 的
  `$x = r \cos \theta$`，重启后的零样本输出为裸 `x = r \cos \theta`，与 P6
  的 A/B 输出一致，确认新 prompt 已生效。证据
  [`reports/phase4/zero-p6-check.json`](../../reports/phase4/zero-p6-check.json)。

证据：[`reports/phase4/prompt_ab/result.json`](../../reports/phase4/prompt_ab/result.json)、
[`README.md`](../../reports/phase4/prompt_ab/README.md)；决策见
[ADR 009](../decisions/009-zero-shot-p6.md)（ADR 008 为历史记录）。

### 2.5 运行环境版本不同，但 adapter 格式兼容

仓库 `cv-vlm`：torch 2.8.0、transformers 4.57.6、peft 0.18.1。
同伴：torch 2.9.1、transformers 5.17.0、peft 0.21.0。

实际验证：PEFT 0.18.1 能加载该 0.21.0 保存的 adapter；只对
`kasa_config`、`use_bdlora` 等新字段给出 warning，不影响权重。504 个 LoRA
张量、33.030M 参数全部映射成功。基座 revision 与 chat template 一致；未使用
同伴附带的 tokenizer 副本，避免覆盖仓库锁定 snapshot。

## 3. 已完成的整合

### 3.1 Artifact

- 复制到 `checkpoints/qwen3vl_lora/phase4-cv-bundle/`：
  - `adapter_model.safetensors`
  - `adapter_config.json`
  - `PROVENANCE.md`（来源、SHA、训练设置、不可比原因）
- 未修改 `cv_bundle/` 原目录；未复制 127 MiB 之外的 tokenizer/模板副本。
- `checkpoints/` 与 `*.safetensors` 已被 `.gitignore` 排除。

### 3.2 配置与注册

- 新增 [`configs/vlm_lora.yaml`](../../configs/vlm_lora.yaml)：
  - 同一 base revision `ebb281ec…`
  - P6 prompt 原文
  - `image_min_pixels: 65536`、`image_max_pixels: 262144`（对齐 adapter 训练）
  - greedy、`max_new_tokens: 256`、BF16/SDPA
  - `adapter_sha256` 与训练 prompt SHA，用于加载时校验
- [`configs/app.yaml`](../../configs/app.yaml) 增加 `qwen3vl_lora`：
  - worker `127.0.0.1:8013`
  - base snapshot + `checkpoints/qwen3vl_lora/phase4-cv-bundle`
- [`app/backend/cogniverse_app/config.py`](../../app/backend/cogniverse_app/config.py)：
  - `MODEL_ORDER` 增加第三个模型
  - 支持 `VLM_LORA_WORKER_URL` 覆盖
- [`src/cogniverse/models/registry.py`](../../src/cogniverse/models/registry.py)：
  - 接受 adapter_config 中“模型目录名”形式的 base path（同伴记录的是
    `/data/liucong/.../Qwen3-VL-4B-Instruct`）
  - 校验 LoRA rank/alpha
  - 校验 `adapter_sha256`，防止复制错文件
- [`app/backend/cogniverse_app/schemas.py`](../../app/backend/cogniverse_app/schemas.py)：
  - 识别请求最多 3 个模型

### 3.3 启动与界面

- [`scripts/start_demo.sh`](../../scripts/start_demo.sh)：
  - 启动第三个 worker `qwen3vl_lora`（端口 8013，base + adapter）
  - 等待三个 worker 都 ready
  - 传入 `VLM_LORA_WORKER_URL`
- [`scripts/stop_demo.sh`](../../scripts/stop_demo.sh)：停止 `lora-worker`
- 前端模型列表本来就由 `/api/v1/models` 动态渲染，无需新增协议；只更新页脚文案。
- 未修改 BTTR/零样本的请求协议和推理路径。

## 4. 实际验证

### 4.1 注册与权重校验

```bash
PYTHONPATH=src envs/cv-vlm/.venv/bin/python - <<'PY'
from pathlib import Path
from cogniverse.models.registry import build_recognizer
rec, info = build_recognizer(
    "qwen3vl_lora",
    Path("configs/vlm_lora.yaml"),
    Path(".cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17"),
    Path("checkpoints/qwen3vl_lora/phase4-cv-bundle"),
    "cpu",
)
print(type(rec).__name__, rec.revision)
PY
```

实际输出：

```text
QwenRecognizer ebb281ec70b05090aa6165b016eac8ec08e71b17+cff9e863f8f386f540938781e06d60e0153db2b2a464eceae4d14ccfedf441e4
```

### 4.2 CPU 加载与单图生成

GPU 0 当前仅剩约 7.6 GiB，GPU 1 被其他用户占用；4B 模型 BF16 权重约 8.3 GiB，
无法在不影响他人的前提下加载。因此用 CPU 做有界 smoke：

```text
base 参数：4.4378 B
LoRA 张量：504，参数：33.030 M
加载耗时：约 3.0 s
单图生成：152 input tokens，10.47 s，max_new_tokens=32
样本：crohme_officialtrain_MfrDB1141.png（在同伴训练集中，仅作链路验证）
输出：2x+1=3
GT：  2x+1=3
```

证据：[`reports/phase4/lora_cpu_load.log`](../../reports/phase4/lora_cpu_load.log)、
[`lora_cpu_infer.log`](../../reports/phase4/lora_cpu_infer.log)、
[`integration_check.json`](../../reports/phase4/integration_check.json)。

这不是 benchmark，不用于报告指标；只证明 adapter 能在本仓库环境正确加载并生成。

### 4.3 自动化检查

```text
PYTHONPATH=src:app/backend envs/cv-web/.venv/bin/python -m pytest \
  tests/unit/test_vlm_config.py tests/web/test_web_api.py -q
14 passed

# cv-eval 环境全量（web 测试由 cv-web 单独跑）
PATH=".cache/nvm/versions/node/v22.22.1/bin:$PATH" \
  PYTHONPATH=src:app/backend envs/cv-eval/.venv/bin/python -m pytest -q
55 passed, 2 skipped

前端 npm run typecheck：通过
前端 npm run build：通过
前端 npm test：3 passed
```

新增测试覆盖：

- LoRA 与零样本使用同一 base revision、同一 BF16/greedy/256 设置；
- LoRA prompt 是 P6，adapter SHA 与训练 prompt SHA 固定；
- API 接受 `bttr + qwen3vl_zero + qwen3vl_lora` 三模型并返回三个结果。

### 4.4 实时 API / 前端模型列表

早期在 8110 启动无 worker 的 FastAPI，先验证配置与前端能显示三个模型：

```text
/api/v1/models → bttr, qwen3vl_zero, qwen3vl_lora
浏览器模型列表：三个模型均出现，状态 unavailable，console errors []
```

截图：[`reports/phase4/web-three-models.png`](../../reports/phase4/web-three-models.png)；
记录：[`reports/phase4/web_models_check.json`](../../reports/phase4/web_models_check.json)。

### 4.5 三模型真实 E2E（已执行）

22:25 左右 GPU 显存释放后，8110 上运行了三个真实 worker（BTTR、Qwen 零样本、
Qwen LoRA），`/api/v1/models` 三者均为 `ready`。用同一张内部 val 图执行一次
完整链路：

```text
python3 scripts/check_web_e2e.py \
  --image data/processed/images/val/crohme_officialtrain_101_edwin.png \
  --models bttr qwen3vl_zero qwen3vl_lora --repeats 1 \
  --output reports/phase4/e2e-three-models.json --note
[1/1] completed bttr=ok(420.1ms) qwen3vl_zero=ok(1666.8ms) qwen3vl_lora=ok(1784.5ms)
```

三个模型都返回 `ok`，并成功创建含 3 个公式条目的笔记。原始输出：

```text
BTTR:   S = ( \sum ... ) r ^ { 2 }
zero:   $$ S = \left( \sum ... \right) r^{2} $$
LoRA:   S=(\sum_{i=1}^{n}\theta_{i}-(n-2)\pi)r^{2}
```

证据：[`reports/phase4/e2e-three-models.json`](../../reports/phase4/e2e-three-models.json)；
三模型均 `ready` 的界面截图：
[`reports/phase4/web-three-models-ready.png`](../../reports/phase4/web-three-models-ready.png)。

> 上述 E2E 的零样本仍是切换前的 P4。2026-12-03 切换为 P6 并重启 8012 后，
> 又跑了一次 `e2e-p6-zero.json`：三模型仍 `completed`，零样本原始输出该样本
> 仍带 `$$` 包裹，规范化后正常。

### 4.6 未运行 / 不可比

- 本仓库内部 val 上的 Phase 4 指标：**NOT_RUN / 不可比**，原因见 §2.2。
- 官方 test 与 `photo_test`：仍为 `NOT_RUN`，未用同伴的 test 结果替代本仓库评测。
- 早先 GPU 显存不足时，启动脚本预检曾按设计拒绝启动（没有启动任何 worker）：

  ```text
  GPU 0 memory used before start: 73565 MiB
  error: GPU 0 has 7589 MiB free; LoRA worker needs about 10-12 GiB.
  exit code 1
  ```

  证据：[`reports/phase4/start_preflight.log`](../../reports/phase4/start_preflight.log)。
  这是 22:25 显存释放前的历史记录，不代表当前状态。

## 5. 启动方式（GPU 可用时）

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
# 默认 8110；当前 8100 被其他用户占用
GPU_ID=0 scripts/start_demo.sh

# GPU 显存不足时只启动两个模型；LoRA 会显示 unavailable
ENABLE_LORA=0 scripts/start_demo.sh
```

三个 worker：

```text
BTTR        127.0.0.1:8011
Qwen zero   127.0.0.1:8012
Qwen LoRA   127.0.0.1:8013
```

Windows 转发：

```powershell
ssh -N -L 8110:127.0.0.1:8110 cxh@<服务器地址>
```

打开 `http://127.0.0.1:8110`，右侧应出现第三个模型
“Qwen3-VL-4B LoRA 微调”。

## 6. 风险与后续

1. **不能把同伴的 61.6% 当作本仓库 Phase 4 结果。** 数据划分和 prompt 都不同。
2. **零样本 prompt 已按用户要求切换为 P6。** 16 条配对 smoke 打平（9/9），
   切换不是统计结论；Phase 3 的 53.28% 仍是旧 P4 的历史结果，未重跑。详见 ADR 009。
3. **2026-12-07 用户决定：不再自己训练 LoRA**，直接把同伴 adapter 作为项目 M3；
   官方 test 可评价该 adapter（test 未参与其训练），但本仓库 val884 不可用，
   E4 25% 数据效率实验因此 `BLOCKED`。报告必须写清外部 provenance。
4. PEFT 0.18.1 加载 0.21.0 adapter 有未知字段 warning；当前实测功能正常。
   若后续升级 PEFT，需重跑 smoke。
5. Web 三模型同时常驻约需 18–20 GiB 显存；启动前必须确认 GPU 余量。
6. 同伴的 `webviz` 未复制进仓库；如需展示，可直接在 `cv_bundle/webviz/`
   起静态服务，或后续把 `data.js` 接入实验看板。

## 7. 产物索引

| 产物 | 路径 |
| --- | --- |
| Adapter | `checkpoints/qwen3vl_lora/phase4-cv-bundle/` |
| 来源说明 | `checkpoints/qwen3vl_lora/phase4-cv-bundle/PROVENANCE.md` |
| LoRA 配置 | `configs/vlm_lora.yaml` |
| 同伴报告副本 | `docs/report/phase4_vlm_slice/` |
| 评测 JSON 副本 | `reports/phase4/eval_json/` |
| CPU smoke | `reports/phase4/lora_cpu_{load,infer}.log` |
| 整合检查 | `reports/phase4/integration_check.json` |
| 三模型 UI 截图 | `reports/phase4/web-three-models.png`（早期）、`web-three-models-ready.png`（就绪） |
| UI 检查记录 | `reports/phase4/web_models_check.json` |
| 启动预检 | `reports/phase4/start_preflight.log` |
| Prompt A/B | `reports/phase4/prompt_ab/` |
| P6 切换后 E2E | `reports/phase4/e2e-p6-zero.json` |
| P6 生效判别样本 | `reports/phase4/zero-p6-check.json` |
| Prompt ADR | `docs/decisions/008-prompt-selection.md` |
| ADR | `docs/decisions/007-phase4-lora-bundle-integration.md` |
