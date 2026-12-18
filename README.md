# CogniVerse

《深度学习》课程第 8 题。把单张手写数学公式图像转写为可编辑 LaTeX，对比 **BTTR 重新训练**、**Qwen3-VL-4B-Instruct 零样本**和**同一 Qwen3-VL 的 LoRA SFT**。正式实验按 CROHME 2014/2016/2019 与独立纸面实拍分集报告，最终提交技术报告、可操作的网页和 10 分钟汇报材料。

当前完成 **Phase 1 数据与统一评测框架**、**Phase 2 BTTR 专用基线**、**Phase 3 Qwen3-VL 零样本**、**Phase 4 adapter 整合**、**Phase 5 E1/E2/E3/E5 评测** 和 **Phase 6 本地 Web 工作台**。官方 test 9/9 完成（M1 28.57%、M2 52.31%、M3 62.15%）；E1 官方 SymLG 结构 ExpRate 也已补（gold-LaTeX 口径：M1 29.09%、M2 60.52%、M3 63.79%；仅结构 46.97% / 82.21% / 83.83%）；490 条实拍 E2 完成（16.73% / 62.45% / 83.67%）；E5 合成退化完成（200 条 test2019 × 7 条件）：BTTR 重模糊 3.5%、重亮度/阴影 6.5%，旋转基本不变；Qwen 零样本 53–57%、LoRA 64–68%，所有配对 CI 含 0。详见 [E5 报告](docs/report/e5_degradation_results.md)。BTTR 正式 30 epoch run：best epoch 25，内部 val Norm-EM 69.00%（3/120 选模）/ 70.02%（10/200 最终）；Qwen 零样本内部 val 884 条 Norm-EM 55.43%（v2 层 A，v1 为 53.28%），render 99.89%；Web 工作台已在 A100 上真实联调 BTTR 与零样本。总体设计见 [实验方案](docs/specs/01_实验方案.md) 与 [系统需求](docs/specs/02_系统需求规格说明书.md)。阶段记录：[Phase 0](docs/progress/phase0.md) · [Phase 2](docs/progress/phase2.md) · [Phase 3](docs/progress/phase3.md) · [Phase 5](docs/progress/phase5.md) · [Phase 6](docs/progress/phase6.md) · [Phase 7](docs/progress/phase7.md)。

## Phase 2 BTTR 基线

BTTR 上游锁定 `third_party/BTTR` 的 commit `43cabd43a3447ed62900182826325bd8810b9238`。Phase 2 直接复用原版 DenseNet 编码器、Transformer 解码器、双向 loss、Adadelta 和双向 beam search；只新增 manifest 数据层、Lightning 2 子类和训练入口。方法与源码映射见 [BTTR 方法文档](docs/report/bttr_method.md)，决策见 [ADR 004](docs/decisions/004-bttr-phase2-training.md)。

数据只使用冻结的内部 train / val（7,951 / 884），指纹 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`。训练标签为 `latex_raw.split()` 对应上游 110 词表，OOV 为 0；选模与调度只监控内部 val 的 `val_norm_em`（`latex-v1`）。三个官方测试集和 `photo_test` 不参与本阶段。

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse

# 正式训练（默认 GPU 0、30 epoch、4 小时自限；配置见 configs/bttr.yaml）
scripts/train_bttr.sh

# 在 tmux 中启动并保留日志
tmux new-session -d -s cv-bttr-main -c "$PWD" \
  "set -o pipefail; scripts/train_bttr.sh 2>&1 | tee reports/phase2/train-main.log; echo EXIT=\${PIPESTATUS[0]} | tee -a reports/phase2/train-main.log"
tail -f reports/phase2/train-main.log

# epoch 级恢复（last.ckpt）；精确续跑可用 --resume-from .../final.ckpt
scripts/train_bttr.sh --resume

# 用统一 runner 推理并评分（示例：内部 val 单样本）
CKPT=checkpoints/bttr/phase2-main-seed42/checkpoints/final.ckpt
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact "$CKPT" --config configs/bttr.yaml --device cuda:0 \
  --split val --sample-id crohme_officialtrain_101_edwin \
  --output results/runs/bttr-smoke/bttr --purpose smoke
CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src \
  envs/cv-eval/.venv/bin/python -m cogniverse.evaluation.runner score \
  --run results/runs/bttr-smoke/bttr --output results/runs/bttr-smoke/bttr/scored

# 训练曲线（示例；--loss-scale 用于校正历史 run 的梯度累积日志缩放）
MPLCONFIGDIR="$PWD/.cache/matplotlib" PYTHONPATH=src envs/cv-eval/.venv/bin/python \
  scripts/plot_bttr_training.py --run checkpoints/bttr/phase2-main-seed42 \
  --output reports/phase2/bttr_formal_curve.png --loss-scale 4
```

单卡映射：micro-batch ≤8、梯度累积 4，有效 batch 约 30.5，接近上游 4×8；FP32。内部 val 每 2 epoch 评估，选模解码 `beam=3, max_len=120`，选定 checkpoint 后再用冻结推理 `beam=10, max_len=200` 复评。`best-*.ckpt` 由 val Norm-EM 选出，`last.ckpt` 用于 epoch 级恢复，`final.ckpt` 保存进程结束时的精确状态。

正式基线的真实内部 val 指标、时延和样例见 [BTTR 正式结果示例](docs/report/bttr_formal_results_example.md)；过拟合检查点的链路验证见 [BTTR 过拟合结果示例](docs/report/bttr_results_example.md)（明确标注为过拟合状态，不是正式基线）。官方测试集的 E1 冻结评测结果见 Phase 5；photo_test 已于 2026-12-12 完成 E2 实拍评测（M1 16.73%、M2 62.45%、M3 83.67%，seed7 附录 6.33%）；E2-B 210 条训练公式不相交实拍于 2026-12-14 完成（M1 17.62%、M2 60.00%、M3 73.33%）。

## Phase 3 Qwen3-VL 零样本

固定 base revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`、`do_sample=false`、`max_new_tokens=256`、图像预算和 BF16/SDPA。**内部 val 884/884 的 Norm-EM 55.43%（v2 层 A；v1 为 53.28%）是 P4 + 1024 的 v2 重评分结果**；2026-12-03 已切换 P6，2026-12-07 又对齐到 `image_min_pixels=65536` 并重跑 `phase5-vlm-zero-p6-val884`：Norm-EM 54.52%、Raw EM 6.56%、render 99.77%、p50 534 ms（P6 + 65536，不能当作 P4 的单变量对照）。见 [ADR 009](docs/decisions/009-zero-shot-p6.md)。16 条错误分析见 [零样本结果](docs/report/vlm_zero_results.md)。配置：[vlm_zero.yaml](configs/vlm_zero.yaml) · 共享契约：[vlm_shared.yaml](configs/vlm_shared.yaml)。官方 test 的 E1 冻结结果见 Phase 5（M2 合并 52.31%）；photo_test E2 已完成（M2 62.45%、M3 83.67%、M1 16.73%）。

## Phase 4 LoRA adapter 整合

组内同伴交付了 Qwen3-VL-4B LoRA adapter。本仓库把它复制到
`checkpoints/qwen3vl_lora/phase4-cv-bundle/`（SHA `cff9e863…41e4`），并作为 Web 模型接入；配置见 [vlm_lora.yaml](configs/vlm_lora.yaml)。adapter 使用同伴的 P6
prompt，训练划分为 8194/441/200；本仓库 Phase 3 原用四行 P4、7,951/884 划分，
因此本仓库 val 884 全部落在同伴训练/验证/prompt 池中，该 adapter **只用于演示，
不能作为本仓库受控 Phase 4 结果**。CPU smoke 已验证 504 个 LoRA 张量、33.030M
参数加载成功并输出 `2x+1=3`；Web 四模型单样本 E2E 也已通过（BTTR 369 ms、seed7 408 ms、
零样本 1642 ms、LoRA 1774 ms）。16 条 base 模型 P4/P6 配对 A/B 打平（9/9），
但用户随后要求统一 prompt；现在零样本与 LoRA 都使用 P6，见
[ADR 009](docs/decisions/009-zero-shot-p6.md)（ADR 008 为历史决策）。详见
[Phase 4 进度](docs/progress/phase4.md)、[ADR 007](docs/decisions/007-phase4-lora-bundle-integration.md)
与同伴报告副本 [docs/report/phase4_vlm_slice/](docs/report/phase4_vlm_slice/)。

## Phase 6 本地 Web 工作台

FastAPI + SQLite + React/TS/Vite/KaTeX。当前接入 **BTTR（我方 Phase 2）**、**BTTR（同伴 seed7 重训）**、**Qwen3-VL 零样本** 与 **Qwen3-VL LoRA** 四个模型。应用是一个真正的 Markdown 笔记工作台：正文支持标题、列表、表格、图片、代码（Java/Python/C/C++/JavaScript/TypeScript/JSON/bash 语法高亮）和公式；“插入”可插入公式块、上传图片识别、图片、可选行列的表格和代码块（语言含“默认”自动高亮）。上传图片后可 50%–400% 缩放、拖动/框选切换并框选多个公式区域；支持多次顺时针 90° 旋转（框选区域同步变换），每个区域单独裁剪、依次识别，结果可编辑并插入当前笔记。BTTR 在 Web 端对照片类非二值图自动做背景归一化 + Otsu 二值化并限制照片宽度（[bttr_web.yaml](configs/bttr_web.yaml)），离线评测仍保持原预处理；同伴 seed7 模型按包内预处理单独接入（[bttr_seed7.yaml](configs/bttr_seed7.yaml)）。真实照片仍可能因域偏移失败，照片场景优先用 VLM；审计见 [BTTR 照片审计](docs/progress/bttr_photo_audit.md)，整合见 [BTTR seed7](docs/progress/bttr_seed7.md)；同伴模型在样例 001 上的 Web 输出为 `k_{0}1+k_{1}(x-1)+k_{1}(x-1)^{3}=0`。md/tex 导出、复制、自动保存、重启/刷新持久化均已在真实服务上验证。

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
scripts/build_web.sh
scripts/start_demo.sh          # 默认 127.0.0.1:8110；GPU 0
# 显存不足时：ENABLE_LORA=0 scripts/start_demo.sh（LoRA 显示 unavailable）

# Windows PowerShell：把服务器 8110 转发到本地 8110
ssh -N -L 8110:127.0.0.1:8110 cxh@<服务器地址>
# 浏览器打开 http://127.0.0.1:8110

scripts/stop_demo.sh
```

服务器 `8000` 与原 `8100` 已被其他用户服务占用，因此本项目默认使用 `8110`，没有
终止他人进程。四个模型同时常驻约需 19–21 GiB 显存。完整启动、排障和端口转发说明见 [Runbook](docs/runbook.md)；架构见 [ADR 005](docs/decisions/005-web-app-architecture.md) 与 [ADR 006](docs/decisions/006-markdown-notes-and-cropping.md)；真实截图与联调结果见 [Web 报告](docs/report/web_app.md)。

实验看板支持逐 run 详情：点击“详情”可切换同 split 的其他模型，查看每例原测试图、Gold、原始输出、规范化预测、编辑距离和结构标签；支持仅看错误、tag/writer 筛选、分页，并展示按 tag/writer 汇总的重灾区和典型 bad case。URL 可直接使用 `?view=experiments&run=<run_id>`。多区域截图：[web-multicrop.png](reports/phase6/web-multicrop.png)；Markdown 截图：[web-markdown.png](reports/phase6/web-markdown.png)；图片/表格/代码高亮截图：[web-content.png](reports/phase6/web-content.png)。

## Phase 7 技术报告

E4 25% 外部训练指导：[E4_25_training_guide.md](docs/e4/E4_25_training_guide.md)；冻结输入包：[E4_25_input_bundle.zip](reports/e4/E4_25_input_bundle.zip)（含 1,988 条 train25、884 条 val、图片、P6 prompt 与校验清单）；E4-25 交付归档与统一评测记录：[E4_25_integration_report.md](docs/e4/E4_25_integration_report.md)（原始交付件在 `reports/e4/E4_25_delivery/`，adapter 在 `checkpoints/qwen3vl_lora/e4-25/`）。

完整技术报告：[Markdown](docs/report/report.md) · [PDF（LaTeX 排版，70 页）](docs/report/CogniVerse_技术报告.pdf) · [LaTeX 源码与编译说明](docs/report/latex/README.md)。报告已整合 E1/E2/E2-B/E3/E4/E5、官方 SymLG、层 A/层 B 诊断、真实照片分布对比和 Web 工作台内容，不再依赖其他 Markdown 文档；Word 版暂时不生成。优化与核查记录见 [V1 记录](docs/report/优化与核查记录.md) 与 [V2 记录](docs/report/技术报告V2优化与核查记录.md)。Phase 7 状态与未完成项见 [docs/progress/phase7.md](docs/progress/phase7.md)：PPT、逐页讲稿、QA 和最终验收仍待制作；E2-B 210 条 test-only 照片已完成导入与三模型评测（M1 17.62%、M2 60.00%、M3 73.33%）；E4-25 探索性单臂已完成统一评测（选中 epoch3：E1 60.08%、E2 78.37%、E2-B 71.43%，M2 为 52.31%/62.45%/60.00%，M3 参考为 62.15%/83.67%/73.33%）。

## Phase 5 统一评测准备

- 实验计划 [results/experiment_plan.json](results/experiment_plan.json) 状态 `E1_COMPLETE`；官方 test 9/9 完成（3,332 条/模型，无缺失）：BTTR 28.57%、Qwen 零样本 52.31%、同伴 LoRA 62.15%（v2 层 A 合并 Norm-EM）。
- **E1 官方 SymLG 结构 ExpRate 已完成**（冻结预测，不重新推理；gold-LaTeX 口径）：M1/M2/M3 合并 **29.09% / 60.52% / 63.79%**，仅结构率 **46.97% / 82.21% / 83.83%**。所有 Norm-EM 正确样本也都 SymLG 正确；官方率更高来自 `q_t`/`q_{t}`、`$...$`、`\left...\right` 等格式等价写法，不是符号识别提升。test2016/test2019 各有 2 条 gold caption 无法转换，官方分母 1,145/1,197；详见 [官方 SymLG 分析](docs/report/structural_exp_rate.md) 与 [自动证据表](reports/phase5/structural_exp_rate.md)。复现：
  ```bash
  .cache/phase1/official/.venv/bin/python scripts/evaluate_structural_exp_rate.py --jobs 8
  .cache/phase1/official/.venv/bin/python scripts/check_structural_exp_rate.py
  PYTHONPATH=src .cache/phase1/official/.venv/bin/python scripts/summarize_phase5.py
  ```
- P6 零样本已重跑 `results/runs/phase5-vlm-zero-p6-val884/`；`image_min_pixels=65536` 与 LoRA adapter 对齐。
- M3 直接使用同伴 LoRA adapter，不再自己训练；E4-25 探索性单臂由组内成员外部训练并交付（train25 1,988 条、3 epoch / 189 步 / 1,207 s），项目组已完成 SHA/参数核验与统一评测：选中 epoch3 层 A 为 E1 60.08%、E2 78.37%、E2-B 71.43%，详见 [E4 整合与评测记录](docs/e4/E4_25_integration_report.md) 与报告 §5.7（见 [Phase 5 §19](docs/progress/phase5.md)）。
- **490 条主公式清单** [docs/photo_test_490.md](docs/photo_test_490.md) / [PDF](docs/photo_test_490.pdf)（7 名组员各 70 条，编号 1–490，每条用 `$$...$$` 渲染）；照片按编号命名后由 [import_photo_test_490.py](scripts/import_photo_test_490.py) 批量导入。Web “实拍标注”保留为 120 条单条修补工具；操作见 [photo_test 标注说明](docs/photo_test_annotation.md)。2026-12-12 已导入 490 张照片并完成 E2 实拍评测；结果见 [E2 结果分析](docs/report/e2_photo_test_results.md)。
- **E2 photo_test 实拍主实验已完成**：490 条、7 人 ×70；M1 BTTR 16.73%、M2 零样本 62.45%、M3 LoRA 83.67%（`latex-v2-strict` Norm-EM）。M1 使用 `configs/bttr_photo.yaml`（`binarize: always`），VLM 保持 RGB、不二值化；seed7 为 E2-AUX 附录（6.33%，同伴预处理对大图未缩放，33.06% failure，不进入主表）。报告：[E2 结果分析](docs/report/e2_photo_test_results.md)。
- 指标中文定义见 [metrics.md](docs/report/metrics.md)：Norm-EM 为主，Raw EM 看格式，SER/NED 看部分正确，Render/Failure 看合法性，p50/p95 看成本。
- 层 A `latex-v2-strict` 已实施并重跑全部评分（v1 备份 `scored-v1/`）；严格等价性见 [latex-equivalence.md](docs/report/latex-equivalence.md)。
- **210 条 test-only 实拍补充测试（E2-B）**：[photo_test_testonly_210.md](docs/photo_test_testonly_210.md) / [PDF](docs/photo_test_testonly_210.pdf)。来自官方 test、排除 adapter/本仓库训练池、单行且 BTTR 词表内，7 人 ×30；2026-12-14 已导入 210 张照片到独立 data root，不修改原 490 条 photo_test。审计/视觉 QA 见 [photo_test_210_import.json](reports/phase5/photo_test_210_import.json)；E2-B 已完成：M1 17.62%、M2 60.00%、M3 73.33%；M3 比 E2 490 的 83.67% 低 10.34 pp，但仍比 M2 高 13.33 pp。详见 [E2-B 报告](docs/report/e2b_photo_test_210_results.md)。
- hard-case 评估（未训练）：[hard_case_evaluation_plan.md](docs/report/hard_case_evaluation_plan.md)。adapter 已覆盖 92.5% hard-case，仅 85 条未见过，不建议直接增量训练。
- 实验看板读取 `results/runs`、训练日志和 `nvidia-smi`，显示已完成指标、训练曲线、实时评测/训练进度和 GPU；见 [Phase 5 进度](docs/progress/phase5.md)。
- E1 结果汇总在 [results/summary/main_results.json](results/summary/main_results.json) 与 `main_results.csv`；配对 bootstrap 见 `results/summary/bootstrap.json`。E1 脚本 [scripts/run_phase5_e1.sh](scripts/run_phase5_e1.sh) 仍需 `CONFIRM=E1`。
- E1-AUX（seed7 附录对照）合并 31.45%，只进附录，不替换 M1；见 [experiment_findings.md](docs/report/experiment_findings.md)。
- **E5 合成退化已完成**：test2019 结构分层 200 条 × 7 条件（clean、轻/重模糊、轻/重旋转、轻/重亮度-阴影），三模型各 200 条；重复测量配对分析，详见 [E5 报告](docs/report/e5_degradation_results.md) 与主报告 §8.1。变换先在 val 校准并冻结，未用 test 调参。
- **E3 结构/长度分组与复核已完成（reviewer1 单人 104/104）**：E1/E2 冻结预测，按 gold 多标签和 train tertile（≤8/9–19/≥20）分组；E1 长公式 M1/M2/M3 为 9.12%/38.39%/52.21%，E2 M3 writer 75.7–95.7%。固定 seed 20261213 抽取 104 条错误/跨模型/正确 QA 复核，reviewer1 已完成 104/104；70 条错误样本自动/人工完全一致 55/70，5 条 M2 样本被判为仅花括号/布局差异；E2 抽样 54/54 未见数据问题。第二 reviewer/双人仲裁待补。Web 复核入口：`?view=e3`（顶部“E3 复核”）；详见 [E3 报告](docs/report/e3_failure_review.md) 与主报告 §9.4。
- E5 复现命令：
  ```bash
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/calibrate_e5_degradation.py
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/build_e5_degradation.py --n 200 --seed 42
  CONFIRM=E5 scripts/run_phase5_e5.sh       # 仅 GPU 0；已有 scored 会跳过
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e5_degradation.py
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e5_degradation.py
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e5_completeness.py
  ```
- E1 失败归因：[failure_analysis.md](docs/report/failure_analysis.md)。重灾区是 integral_sum、subscript、nested、长公式、上下标附着和近形符号；当前官方 v2（层 A）M2 52.31%；层 B 额外诊断 58.16%；v1 下曾有 34 个别名失败。不能用官方 test 反向调 prompt。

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
CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" PYTHONPATH=src "$EVAL_PY" -m pytest -q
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
- `cv-web` 是独立的 FastAPI + Pillow + PyYAML 运行环境；模型 worker 仍在 `cv-bttr` / `cv-vlm`。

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
- `src/cogniverse/training/` 是 BTTR manifest 数据层、Lightning 2 模块子类、单卡训练/续跑入口；`scripts/train_bttr.sh` 与 `scripts/plot_bttr_training.py` 是训练与曲线工具。
- `src/cogniverse/workers/` 是隔离模型 worker；`app/backend/` 是 FastAPI/SQLite/队列；`app/frontend/` 是 React/TS/Vite/KaTeX 工作台。
- `configs/`、`envs/` 和 `third_party/` 记录模型与应用配置、环境锁及上游来源。
- `reports/` 保存环境检查和阶段运行证据。`results/` 用于未来正式实验。
- `docs/decisions/`、`docs/progress/`、`docs/report/` 分别记录项目决策、阶段结果与报告素材。
