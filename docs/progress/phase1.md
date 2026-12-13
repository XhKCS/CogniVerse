# Phase 1｜CROHME 数据工程与统一评测

日期 2026-11-30（Asia/Shanghai）。范围为数据转换、划分、审计、指标、推理契约和小规模验证。设计和冻结细节见 [数据契约](../data_contract.md)。

## 兼容入口和环境

BTTR 上游旧 CLI 在 Lightning 2 仍会在 import 阶段失败。Phase 0 的项目入口通过 `Trainer.fit` 复用原版网络和损失，在 CPU/A100 上已验证参数更新、checkpoint 保存重载与解码。Phase 1 使用同一 GPU checkpoint 验证了统一 runner，走原版 BTTR 的解码核心以及 bool mask，绕开旧 CLI 和使用 `test_year` 做验证的 datamodule。完整的内部 val checkpoint 选择属于 Phase 2。 [Phase 0 兼容证据](../../reports/phase0/bttr_cuda.json) · [BTTR 兼容 ADR](../decisions/002-bttr-compatibility.md)

项目自有 `.cache/nvm` 使用 nvm 0.40.4（commit `62387b8f92aa012d48202747fd75c40850e5e261`）、Node 22.22.1、npm 10.9.4。系统 `/usr/bin/node --version` 仍为 12.22.9。nvm 通过当前 shell 加载，npm 使用项目缓存。Python 数据和评测依赖锁在 cv-eval，BTTR、VLM、Web 保持各自环境。GPU 只使用已获批准的 GPU 0，三条模型串行。GPU 0 前后可用 81,154 MiB，GPU 1 的已用状态保持，未终止服务器进程。 [GPU 启动前](../../reports/phase1/gpu-before.csv) · [GPU 结束后](../../reports/phase1/gpu-after.csv)

## 数据和产物

| 划分 | 最终记录数 | 状态 |
| --- | ---: | --- |
| train / val | 7,951 / 884 | PASS，全部从官方原始 train 切出 |
| train25 | 1,988 | PASS，train 的确定性长度分层子集 |
| test2014 / test2016 / test2019 | 986 / 1,147 / 1,199 | PASS，图片、标签和 manifest 审计 |
| photo_dev / photo_test | 0 / 0 | NOT_RUN，等待采集和双人复核 |

- 完整核验 12,167 个 canonical PNG 的文件 SHA 和像素 SHA，未发现跨 split 的原 ID、文件或像素精确冲突。5,841 张图有可匹配的匿名 writer 元数据，train/val 的已知 writer 分别为 294 / 39 人，交集为空。
- 4 对 pHash 近邻都在 train/val。逐对查看笔画后判断为独立书写，保留四对，近邻决定进入指纹。固定 seed 42 查看了 10 个 train 和 10 个 val 图文对，覆盖分式、根式、上下标和求和。个别孤立字母有大小写歧义，保留原始标签。这里是 Codex 的视觉检查，成员人工二次复核记 `NOT_RUN`。本地检查图及索引保存在 `.cache/phase1/review/`。 [近邻记录](../../configs/crohme_near_review.json)
- 冻结主数据指纹为 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`。同路径重新运行 `prepare`，所有冻结文件字节一致。ShareGPT 三个 JSON 注册集通过项目全量检查和 LLaMA-Factory 各一条的实际解析。三条样本均核对了 label、EOS、前缀 masking、processor 网格及图像张量一致性。 [指纹](../../reports/phase1/dataset_fingerprint.json) · [SFT 验证日志](../../reports/phase1/sft-upstream.log)
- 标签 [长度图](../../reports/label_lengths.svg)、[结构图](../../reports/label_structures.svg) 和 [数据审计](../../reports/data_audit.json) 已生成。源许可继续采用 Phase 0 核查的 CROHME CC BY-NC-SA 3.0 与各子数据原版权。实拍采集和标签复核仅模板。 [来源清单](../../third_party/README.md) · [照片采集协议](../data/photo_protocol.md)

## 实际执行和结果

主要命令在项目根目录运行。模型只读取内部 val 的两个共同 ID，分别为 `crohme_officialtrain_MfrDB2852` 和 `crohme_officialtrain_MfrDB3374`。全部输出注明 `purpose=smoke`。

| 命令或验证 | 退出码 | 结果 |
| --- | ---: | --- |
| `git clone --branch v0.40.4 --depth 1 …/nvm.git .cache/nvm`，`nvm install 22.22.1` | 0 / 0 | Node 官方二进制校验通过，由当前 shell 启用 |
| `npm --prefix app/frontend ci --ignore-scripts --no-audit --no-fund`，`npm --prefix app/frontend test` | 0 / 0 | 锁定 KaTeX 0.19.1，3 个测试通过 |
| `uv sync --project envs/cv-eval --cache-dir .cache/uv`，`uv lock --check --offline --project envs/cv-eval --cache-dir .cache/uv` | 0 / 0 | 独立 CPython 3.12.14 评测环境已安装、验证锁 |
| `python3 scripts/fetch_crohme_writers.py --output .cache/phase1/network-train-inkml.zip`，`cmp … data/raw/crohme2013-train-inkml.zip` | 0 / 0 | 实际 HTTP Range 下载、SHA 校验、字节对比通过 |
| `python -m cogniverse.data.prepare --data-root .cache/phase1/freeze-reviewed`，`python -m cogniverse.data.prepare` | 0 / 0 | 录入四项复核后重建及原地复核均通过 |
| `python -m cogniverse.data.audit` | 0 | 全量校验、统计、预览与指纹导出通过 |
| cv-vlm Python 调用 `get_dataset_list`、`SharegptDatasetConverter` 与 `inspect_supervision` | 0 | 三种 SFT 数据均可被真实 LLaMA-Factory / Qwen processor 读入 |
| `PYTHONPATH=src envs/cv-eval/.venv/bin/python -m pytest -q` | 2 → 0 | 首次扫描了上游 repo 的测试目录，引入上游依赖错误。通过 `pytest.ini` 限定项目测试后，34 项通过。 [首次日志](../../reports/phase1/pytest-initial-collection.log) · [最终日志](../../reports/phase1/pytest.log) |
| `cogniverse.evaluation.runner run` 三路 CUDA、`score` 三路 | 全部 0 | 同两图每路 2/2 预测且 CUDA 显存峰值与生成长度均有实测值。 |
| 单样本 BTTR CUDA 与部分 run `--resume` | 0 / 0 | 单样本 1/1。部分 run 保留第一行字节不变，备份一次模拟残写并在真实 GPU 补完第二条。 [续跑日志](../../reports/phase1/gpu-resume.log) · [单样本日志](../../reports/phase1/gpu-single.log) |
| 用缺少一条预测的复制 run 执行 `score`、`score --fill-missing`、尝试覆盖既有推理 run | 1 / 0 / 1 | 严格拒绝缺行、显式填入一次失败、拒绝覆盖。 [测试日志](../../reports/phase1/runner-guards.log) |

GPU 命令的主要参数如下。完整配置、实际命令、模型摘要、像素预算和 SHA 见每个本机 run 的 `run_meta.json`。

```bash
export CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
export HF_HOME="$PWD/.cache/huggingface" HF_HUB_OFFLINE=1
export CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node"
ids=(--sample-id crohme_officialtrain_MfrDB2852 --sample-id crohme_officialtrain_MfrDB3374)
runner=cogniverse.evaluation.runner
snapshot=.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17
bttr_checkpoint=.cache/phase0/bttr-cuda-seed42/epoch=0-step=1.ckpt
# .cache/phase1/bttr-smoke.yaml fixes beam_size=3, max_len=16, alpha=1.0.
envs/cv-bttr/.venv/bin/python -m "$runner" run --model bttr --device cuda:0 --split val "${ids[@]}" \
  --config .cache/phase1/bttr-smoke.yaml --artifact "$bttr_checkpoint" --output .cache/phase1/gpu/bttr
envs/cv-vlm/.venv/bin/python -m "$runner" run --model qwen3vl_zero --device cuda:0 --split val "${ids[@]}" \
  --config configs/vlm_zero.yaml --artifact "$snapshot" --output .cache/phase1/gpu/qwen3vl_zero
envs/cv-vlm/.venv/bin/python -m "$runner" run --model qwen3vl_lora --device cuda:0 --split val "${ids[@]}" \
  --config configs/vlm_zero.yaml --artifact "$snapshot" --adapter .cache/phase0/qwen-lora-seed42 \
  --output .cache/phase1/gpu/qwen3vl_lora
for model in bttr qwen3vl_zero qwen3vl_lora; do
  envs/cv-eval/.venv/bin/python -m "$runner" score --run ".cache/phase1/gpu/$model" \
    --output ".cache/phase1/gpu/$model/scored"
done
```

| GPU 0 smoke | 预测覆盖 | CUDA allocated 峰值 MiB | 可渲染 |
| --- | ---: | ---: | ---: |
| BTTR Phase 0 一步 checkpoint | 2/2 | 46.29 | 0/2，两条记录触及 Phase 0 长度上限 |
| Qwen3-VL 零样本 | 2/2 | 8,503.86 | 2/2 |
| Qwen3-VL Phase 0 两步 LoRA adapter | 2/2 | 8,639.40 | 2/2 |

证据位于 `.cache/phase1/gpu/{bttr,qwen3vl_zero,qwen3vl_lora}/` 的 `run_meta.json`、`predictions.jsonl`、`scored/metrics.json` 和 `sample_metrics.jsonl`。评测日志摘要可直接查看。 [BTTR](../../reports/phase1/gpu-bttr-score.log) · [零样本](../../reports/phase1/gpu-qwen3vl_zero-score.log) · [LoRA](../../reports/phase1/gpu-qwen3vl_lora-score.log)

## 结构 ExpRate 状态

- 官方工具链小夹具 `PASS / 0`。从 RIT 归档的 `evaluationTools/convert2symLG.zip` 运行 `bash tex2symlg <texdir> <lgdir>`，生成 4 个符号和 3 条关系的 SymLG。使用 LgEval `c94f6dd2d965bb8faabf0680d1a4fde7761d76cc` 与 `msg_debug` `dbadd74ef1f6c06129e0361be03d47a7ceab7c43` 执行 `bash "$LgEvalDir/bin/evaluate" pred gold`，输出 `same.lg=Correct` 与 `changed.lg=Incorrect`。 [转换日志](../../reports/phase1/official-conversion.log) · [评估日志](../../reports/phase1/official-structural.log)
- 服务器起初缺 Pandoc 和 Perl XML::LibXML。通过 `apt-get download --print-uris` 定位 Ubuntu 包，下载后用 `dpkg-deb -x` 解包在项目缓存中，补本地 cmark 库和 Pandoc templates。另用专用 uv venv 安装 LgEval 依赖、容量很小的 converter 额外依赖和官方 `msg_debug` checkout。使用进程级 `PATH`、`LD_LIBRARY_PATH`、`PERL5LIB`。初次 evaluator 导入缺 `msg_debug`，退出 1，已补齐复跑。 [初次错误日志](../../reports/phase1/official-structural-partial.log) · [LgEval 官方项目](https://gitlab.com/dprl/lgeval)
- Phase 1 时正式 CROHME 结构 ExpRate 为 `NOT_RUN`；Phase 5 已补 E1 全量结果（gold-LaTeX 口径，见 [phase5 §16](phase5.md)）。当时待办是逐年验证官方真值图与 BTTR 图像 ID 的映射、转换失败策略和完整覆盖率；项目 Norm-EM 只比较规范化公式 token，正式报告中分别注明口径。

## Phase 2 入口与剩余事项

- 使用 `data/manifests/train.jsonl`、`data/manifests/val.jsonl` 与 `configs/bttr.yaml` 中登记的路径。先运行下面的审计及新项目入口，再按 Phase 2 实现 manifest datamodule、32–64 条过拟合和内部 val 选模。
- Phase 1 只跑内部验证 smoke。正式 BTTR/VLM 训练、官方测试集推理、模型性能比较均为 `NOT_RUN`。
- 部分原始数据缺 writer 注释。独立纸面照片及二人标签审核尚待采集，依照已提供模板更新指纹。

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.data.audit
PYTHONPATH=src:third_party/BTTR envs/cv-bttr/.venv/bin/python \
  -m cogniverse.evaluation.runner run --help
```
