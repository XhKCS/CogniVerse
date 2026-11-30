# Phase 0｜初始化、需求调研和可行性验证

日期 2026-11-30（Asia/Shanghai）。依据 [项目协作规范](../../AGENTS.md)、[课程 PDF](../specs/深度学习大作业选题.pdf) 第 1、2、5 页、[实验方案](../specs/01_实验方案.md)、[SRS](../specs/02_系统需求规格说明书.md) 和 [Phase 0 要求](../specs/prompts/Phase0_项目初始化与可行性验证.md)。课程选题要求比较 BTTR、零样本 VLM 与 LoRA 微调 VLM，评估规范化整式正确率、符号编辑距离和渲染成功率，另测真实纸面照片。

## 产物

- 补齐 SRS 物理目录和 gitignore，建立 [README](../../README.md)、四个配置模板、三个独立 uv 项目和锁文件。工作区起点为 clean `master`，`6af7137`。
- 在 `third_party/BTTR` 和 `third_party/LlamaFactory` 克隆官方源码，保留 commit 与许可副本。[上游来源清单](../../third_party/README.md)
- 新增项目级 CLI，核查源码 ZIP、本机环境、BTTR 一步训练以及 Qwen 零样本和 LoRA smoke。验证证据位于 [reports](../../reports)，临时数据、权重和训练输出位于项目自己的 `.cache/`。
- 形成 [环境与来源 ADR](../decisions/001-environments-and-sources.md)、[BTTR 兼容 ADR](../decisions/002-bttr-compatibility.md)、[Qwen 输入与 LoRA ADR](../decisions/003-vlm-processor-and-lora.md) 及 [背景与产品调研](../report/background_research.md)。

## 环境与上游核查

| 项目 | 实测与来源 |
| --- | --- |
| GPU | 两张 NVIDIA A100 80GB PCIe，计算能力 8.0。GPU 0 空闲 61,485 MiB，GPU 1 空闲 6,695 MiB，为 14:15 左右快照。GPU 0 经 cxh 明确授权用于短时验证，保留既有任务。 |
| CUDA | 驱动 570.124.06，`nvidia-smi` 报告 CUDA 12.8 上限，`nvcc` toolkit 12.8.61，两个 torch wheel 的 runtime 为 12.8。FP32 与原生 BF16 的 8×8 矩阵计算均得到 16。 |
| Python / uv | 系统 Python 3.10.12，Conda 不在 PATH。uv 0.12.15 和既有 CPython 3.12.14 用于 `cv-bttr`、`cv-vlm`、`cv-web`。三个 `uv.lock` 均通过离线检查。 |
| 磁盘 / 前端 | 初始项目盘约 1.2 TiB 可用，`/tmp` 与 home 所在盘约 115 GiB 可用。系统 Node 12.22.9，npm 8.5.1。FastAPI 等三个 Python 包从独立 Web 环境正常导入。 |
| 执行与网络 | 沙箱内无 `/dev/nvidia*`，`nvidia-smi` 退出 9。默认沙箱访问 GitHub / HF / PyPI / PyTorch 均连接失败。获准在沙箱外执行对应操作后，NVML、四个外部来源和 RIT 官方分段下载可用。PyPI 整站索引 GET 超时后，使用包级索引和 uv 正常安装。 |
| 模型缓存 | 初始 HF/ModelScope/共享模型目录未找到目标模型。用户明确授权固定 revision 的 Qwen 权重下载，选择项目自有缓存路径。 |
| 参考应用 | PDF 第 5 页的应用链接为 HTN，仓库 README 描述手写证明/笔记转经整理的 LaTeX。调研另核实 Mathpix Snip、MyScript Notes 和 OneNote。 |

机器可读诊断见 [可访问 GPU 的环境审计](../../reports/env_audit.json) 和 [默认沙箱审计](../../reports/phase0/env_sandbox.json)。

### CROHME 源数据

- RIT 的 TC11 官方汇总包 HEAD 为 HTTP 200、381,671,483 bytes，支持 Range。读取中央目录确认包含 2014、2016、2019 对应数据与 `convert2symLG.zip`。进一步读取原包顶层 README、2019 离线任务 README 和 2013 训练 InkML 子包，核验成员 CRC。官方 README 为 2013、2014、2016、2019 手写集合标 CC BY-NC-SA 3.0，2013 汇入子集注明保留各自原版权。项目本地用于课程研究，避免再分发原始及派生数据。[RIT 发布](https://www.cs.rit.edu/~dprl/software.html) · [TC11 发布条款](https://tc11.cvc.uab.es/datasets/ICDAR2019-CROHME-TDF_1)
- BTTR ZIP 为 26,306,075 bytes，SHA256 为 `e6404e6ae6db7d7d93a10c75f1edc3e6d81bda100f42a0a67a3944a0965a05ce`。每个 split 为同级 `caption.txt` 加同 ID 的 BMP，标注形如 `样本ID + 空白 + LaTeX token 序列`。全部样本可解码为灰度 L，四角像素均为 0。词表文件有 110 个公式 token，运行时另加 PAD、SOS、EOS，train 无词表外 token。ZIP 含 macOS 元数据和 `.DS_Store`，CRC 通过。
- 官方 2013 TrainINKML 子包有 8,836 个唯一式图 ID。BTTR train 中 8,835 个 ID 与其全部匹配，原始包独有 `MfrDB3088`，具体缺失原因未知。后续实验使用 BTTR 提供的数据版本，保留差异记录。
- 识别和训练 smoke 只读取官方 `train/`。三个官方测试集仅核查文件完整性、配对和模式。

| ZIP 目录 | 标注条数 | 可解码 BMP | 缺图 / 无标注 / 重复 ID |
| --- | ---: | ---: | --- |
| `train/` | 8,835 | 8,835 | 0 / 0 / 0 |
| `2014/` | 986 | 986 | 0 / 0 / 0 |
| `2016/` | 1,147 | 1,147 | 0 / 0 / 0 |
| `2019/` | 1,199 | 1,199 | 0 / 0 / 0 |

机器证据见 [ZIP 审计](../../reports/phase0/bttr_archive.json)、[BMP 解码](../../reports/phase0/bttr_image_modes.json)、[官方包远程索引](../../reports/phase0/crohme_official_index.json) 和 [官方训练 ID 比对](../../reports/phase0/crohme_train_comparison.json)。

## 关键执行命令与退出状态

命令从项目根目录运行。联网安装、下载以及 GPU 硬件访问在获准的沙箱外完成。下表保留成功命令和定位阻塞的首次失败。默认 Python 环境和其他用户实验均保持原配置。

| 命令 | 退出码 | 观察结果 |
| --- | ---: | --- |
| `git status --short --branch`、`git log -4 --oneline` | 0 | 项目根为 `CogniVerse/`，master 初始 clean，唯一提交 `6af7137`。 |
| `uvx --offline --cache-dir /tmp/cogniverse-pdf-uv --from pypdf==6.4.0 python -c '…PdfReader…'`，设置 `UV_TOOL_DIR=/tmp/cogniverse-pdf-tools` | 0 | 提取全部 6 页和第 2、5 页超链接。PDF 有若干无效交叉引用警告，正文及选题链接可读取。 |
| `nvidia-smi`，默认沙箱 | 9 | 设备节点不可见。沙箱外重跑退出 0，读取驱动、两卡显存与占用情况。 |
| `/usr/local/cuda/bin/nvcc --version`、`df -h . /tmp /home/cxh /data` | 0 / 0 | toolkit 12.8.61，项目盘初始可用约 1.2 TiB。 |
| `git ls-remote --symref https://github.com/Green-Wood/BTTR.git HEAD`、`git ls-remote --symref https://github.com/hiyouga/LlamaFactory.git HEAD` | 0 / 0 | 分别锁定 `43cabd4…` 和 `1dd33ba…`。 |
| `git clone --depth 1 https://github.com/Green-Wood/BTTR.git third_party/BTTR`、`git clone --depth 1 https://github.com/hiyouga/LlamaFactory.git third_party/LlamaFactory` | 0 / 0 | checkout commit 和本地许可证副本已逐一复核。 |
| `sha256sum third_party/BTTR/data.zip`、`PYTHONPATH=src python3 -m cogniverse.phase0.archive --output reports/phase0/bttr_archive.json` | 0 / 0 | ZIP SHA、CRC、按年标注和图像配对全部通过。初版使用 `hashlib.file_digest` 在 3.10 上退出 1，已换成兼容实现并复跑。 |
| `curl -ILsS --max-time 15 https://www.cs.rit.edu/~dprl/data/TC11_package_CROHME2019.zip` | 0 | 远端返回 HTTP 200、Range 支持和 381,671,483 bytes。 |
| 对同一 URL 执行 `curl -fLsS -r -65536`、`-r 381517326-381671460`、`-r 381515788-381517325`、`-r 307141192-307141707`、`-r 15653247-38006112` | 0 | 取得 ZIP 末尾索引、中央目录、两份 README 和 2013 TrainINKML。按中央目录 CRC 解压指定成员，Python `ZipFile.testzip()` 校验训练子包，按 stem 比对 BTTR ID。 |
| `uv sync --project envs/cv-bttr --cache-dir .cache/uv --python <CPython 3.12.14>` 与对应 `cv-web` 命令 | 0 / 0 | 分别安装 45、14 个包。BTTR CUDA wheel 下载约 8 分钟；Web 模块导入及空 OpenAPI 生成通过。 |
| `uv lock --project envs/cv-vlm --cache-dir .cache/uv --python <CPython 3.12.14>` | 0 | 解析 123 个条目，锁定 LLaMA-Factory Git commit。 |
| `uv sync --locked --project envs/cv-vlm --cache-dir .cache/uv --python <CPython 3.12.14>`，与 cv-bttr 首次安装并行 | 2 | 共享 torch wheel 的缓存锁等待 300 s。待 BTTR 安装结束，加 `--offline` 顺序重跑退出 0，安装 122 个包。 |
| 三环境分别运行 `uv lock --check --offline --project envs/<profile> --cache-dir .cache/uv` | 0 | 锁文件全部有效。 |
| `envs/cv-vlm/.venv/bin/llamafactory-cli version` | 0 | 版本为 `0.9.6.dev0`，另外确认可导入 `run_exp` 与 HF 原生 Qwen 模型类。 |
| `envs/cv-bttr/.venv/bin/python third_party/BTTR/train.py --help` | 1 | 复现上游 Lightning 1.x CLI 导入错误。用没有样本的空 dataloader 调用旧 `LitBTTR` 的 `Trainer.test` 也退出 1，触发被移除的 `test_epoch_end`，没有执行任何官方测试。 |
| `PYTHONPATH=src envs/cv-vlm/.venv/bin/python -m cogniverse.phase0.vlm_smoke prepare --work-dir .cache/phase0/vlm-seed42` | 0 | 从 train 内固定 seed=42 抽 4 张，2 张只作 SFT、2 张留出给推理流程。 |

下列硬件及模型命令对应最终报告的样本与配置。日志记录使用 `set -o pipefail`，保留被测命令的退出状态。BTTR、VLM 的模型参数、数据哈希与状态见相邻 JSON。

```bash
CUDA_VISIBLE_DEVICES=0 CV_PYTHON=envs/cv-bttr/.venv/bin/python \
  scripts/check_env.sh --cuda --output reports/env_audit.json

PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python \
  -m cogniverse.phase0.bttr_smoke --device cpu --work-dir .cache/phase0/bttr-cpu-seed42 \
  --report reports/phase0/bttr_cpu.json

CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python \
  -m cogniverse.phase0.bttr_smoke --device cuda --work-dir .cache/phase0/bttr-cuda-seed42 \
  --report reports/phase0/bttr_cuda.json

REV=ebb281ec70b05090aa6165b016eac8ec08e71b17
MODEL_DIR="$PWD/.cache/models/Qwen3-VL-4B-Instruct/$REV"
export HF_HOME="$PWD/.cache/huggingface"
UV_TOOL_DIR="$PWD/.cache/uv-tools" HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=90 \
  /home/cxh/.local/bin/uvx --cache-dir .cache/uv --from huggingface-hub==0.36.0 \
  hf download Qwen/Qwen3-VL-4B-Instruct --revision "$REV" --local-dir "$MODEL_DIR"
sha256sum -c reports/phase0/qwen_weights.sha256

export CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src HF_HUB_OFFLINE=1 MPLCONFIGDIR="$PWD/.cache/matplotlib"
envs/cv-vlm/.venv/bin/python -m cogniverse.phase0.vlm_smoke zero --model-dir "$MODEL_DIR" \
  --work-dir .cache/phase0/vlm-seed42 --report reports/phase0/qwen_zero.json
envs/cv-vlm/.venv/bin/python -m cogniverse.phase0.vlm_smoke lora --model-dir "$MODEL_DIR" \
  --work-dir .cache/phase0/vlm-seed42 --adapter-dir .cache/phase0/qwen-lora-seed42 \
  --report reports/phase0/qwen_lora.json
envs/cv-vlm/.venv/bin/python -m cogniverse.phase0.vlm_smoke adapter --model-dir "$MODEL_DIR" \
  --work-dir .cache/phase0/vlm-seed42 --adapter-dir .cache/phase0/qwen-lora-seed42 \
  --report reports/phase0/qwen_adapter.json
```

首次 Qwen 推理的 Transformers 日志提示 `do_sample` 被模型默认值回填。设置 `use_model_defaults=False` 后重新执行零样本与 adapter 推理，两条命令均退出 0，最终 JSON 记录 `greedy_search`。首次诊断输出保留在本机 `.cache/phase0/initial-generation/`。

## 可行性结果

| 检查 | 状态 / 退出码 | 实测结果 |
| --- | --- | --- |
| CUDA FP32 和原生 BF16 | PASS / 0 | A100 GPU 0 实际分配并完成张量乘法，两种精度均得到 16。[环境审计](../../reports/env_audit.json) |
| BTTR 原版旧入口 + 现代依赖 | FAIL / 1 | 旧 CLI 导入失效，旧测试 hook 已移除。兼容入口复用同一模型、损失和双向搜索。[兼容 ADR](../decisions/002-bttr-compatibility.md) |
| BTTR CPU | PASS / 0 | 官方 train 两张样本训练一步，第三张留出。loss 4.6724，decoder 梯度范数 3.7281，成功保存重载 checkpoint 和生成 beam 候选。包含两图不同尺寸的 bool padding mask。[CPU 结果](../../reports/phase0/bttr_cpu.json) |
| BTTR GPU 0 | PASS / 0 | 同样本与结构完成一步，loss 4.6784，梯度范数 3.7050，CUDA 峰值 allocated 601.83 MiB。模型参数 6,375,425。随机初始化后只更新一步，原始解码未形成有效公式。[GPU 结果](../../reports/phase0/bttr_cuda.json) |
| Qwen 权重下载与验证 | PASS / 0 | HF 下载 14/14 个文件，耗时约 17 min 29 s。两个 BF16 权重分片合计 8,875,719,344 bytes，SHA256 和 HF 对应 revision 的分片校验值一致。[分片校验](../../reports/phase0/qwen_weights.log) |
| Qwen 零样本 | PASS / 0 | BF16 + SDPA 贪心生成，2 张真实留出图均非空、未撞 token 上限。模型加载 2.480 s，峰值 allocated / reserved 8,509.04 / 8,522.00 MiB。两条原始生成均带数学显示定界符，保留原文。[M2 原始输出](../../reports/phase0/qwen_zero.json) |
| LLaMA-Factory LoRA SFT | PASS / 0 | 相同 base 和 processor，2 张 train 图、2 次 optimizer step。loss 1.1369、1.6432。训练日志内训练循环 2.3795 s，含加载、预处理与保存约 9.056 s。峰值 allocated / reserved 9,159.82 / 9,358.00 MiB。[M3 结果](../../reports/phase0/qwen_lora.json) · [训练日志摘录](../../reports/phase0/qwen_lora_summary.log) |
| Qwen adapter 重载 | PASS / 0 | 新进程用同一 base 和推理配置重载 adapter，对同两张留出图生成。加载 3.642 s，峰值 allocated / reserved 8,716.48 / 8,762.00 MiB。[M3 原始输出](../../reports/phase0/qwen_adapter.json) |
| 官方测试、结构 ExpRate、正式吞吐预算与训练 | NOT_RUN | 官方测试只核查数据文件。正式训练窗口和吞吐探测留待 manifest、评测协议和硬件窗口确定。 |

LoRA 核验两条监督样本的 prompt token、像素张量及网格完全对齐。前缀分别有 121/128 token，均被 −100 屏蔽；输出保留全部公式及 EOS。只有语言模型 LoRA 的 33,030,144 个参数可训（0.7388%），共 504 个 FP32 adapter 张量，其中 252 个 LoRA B 张量更新为非零。视觉塔和 projector 均冻结。训练产物在 `.cache/phase0/qwen-lora-seed42/`，包含 adapter、两个 step 的损失及 Trainer 状态。完整 trainer 日志在 `reports/phase0/qwen_lora.log`，含上游打印的监督样例，保存在本机并加入 gitignore。

| 同图识别 smoke | 视觉 token | 零样本时延 ms | LoRA adapter 时延 ms |
| --- | ---: | ---: | ---: |
| `MfrDB1576` | 90 | 3,824.98 | 3,590.47 |
| `MfrDB0007` | 70 | 944.22 | 1,204.06 |

时延从读取样图至 GPU 同步，包括预处理和生成。两次独立进程的首图包含冷启动开销。表中数据用于可运行性验证，正式精度、时延和吞吐仍需在固定评测配置下采集。

## 当前风险和处理顺序

| 风险或未完成项 | 影响与后续验证 |
| --- | --- |
| BTTR legacy datamodule 以 `test_year` 作为训练验证集 | 按 Phase 1 manifest 接入内部 val 后，验证正式 checkpoint 和 ReduceLROnPlateau 只读取 val。当前 smoke 已绕开这一入口。 |
| BTTR 旧版 batch 阈值会忽略部分样本 | Phase 1/2 用 manifest 审计每条样本，正式训练明确记录超长或过大情况，正式评测需覆盖冻结测试集。 |
| 官方在线原始包与 BTTR 图像范围不同 | 保持课程指定 BTTR 数据口径。结构评测需核对官方 ID 至离线 BMP 的映射，以及工具与标签图覆盖率。 |
| Qwen 输入预算存在两层 resize | Factory 的面积预规格化与 HF 的 patch 网格限制是两层独立处理。当前四张 smoke 图片已通过实际链路，仍需对内部 val 的极端长宽比、长标签和截断做覆盖检查。 |
| 共享 GPU 及样本规模差异 | 峰值和耗时仅对应这组很小的样本。正式单卡训练前预留 GPU 0 窗口，测代表性 train/val 批次的显存、步时、验证和保存开销。 |
| Node 12 及独立实拍未完成 | 在 Phase 1 核验并锁定 KaTeX 的可执行环境；开始记录纸面样本的标注与分组协议。 |

交付复核通过。Ruff lint 与格式检查、Python compileall、Bash 语法检查、三个 CLI 的 `--help`、`git diff --check`、证据 JSON 的状态与交叉一致性断言、文档相对链接检查均退出 0。两个上游 checkout 的 `git status --short` 输出为空。

## 进入 Phase 1 的条件

1. 从 **`third_party/BTTR/data.zip`** 启动。先执行下面的复核命令。官方原版的可选来源是 RIT 汇总包，需核查年份标签映射，保持与 BTTR 图像数据版本独立。
2. 仅在 8,835 条 BTTR train 内做约 90/10 划分。优先核实是否有可靠 writer/group 映射，再决定是否用固定 seed=42 做长度或结构分层；审计跨 split ID、SHA256 和近重复。最终保存 manifest、处理日志和 dataset fingerprint。三个官方 test 直接保留为独立实验集。
3. 新建 `cogniverse.data.prepare` 等实际入口并记录命令，先冻结统一 tokenizer、Norm-EM/SER/渲染策略及失败计入规则。校验完整覆盖、规范化幂等和 LoRA ShareGPT 的视图对齐。Phase 0 脚本仅负责审计和小样本流程。
4. 如需汇报正式结构 ExpRate，验证官方 LG、BTTR ID 映射和工具的可执行性及覆盖率。可准备独立 Node 版本供 KaTeX 渲染评测。实拍按方案分 `photo_dev` 和 `photo_test`，写入 consent/label 复核流程。
5. Phase 1 数据工程可以在 CPU 启动。正式 GPU 训练需另行确认使用窗口，启动前复查 GPU 0 空闲显存，先跑代表性内部 train/val 的短预算预检，再选择训练时长。

```bash
test "$(git -C third_party/BTTR rev-parse HEAD)" = 43cabd43a3447ed62900182826325bd8810b9238 \
  && printf '%s  %s\n' e6404e6ae6db7d7d93a10c75f1edc3e6d81bda100f42a0a67a3944a0965a05ce \
     third_party/BTTR/data.zip | sha256sum -c
PYTHONPATH=src python3 -m cogniverse.phase0.archive --output reports/phase0/bttr_archive.json
```
