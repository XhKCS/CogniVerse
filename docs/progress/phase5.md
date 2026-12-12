# Phase 5｜统一评测、实验看板与 photo_test 标注准备

日期 2026-12-07 至 2026-12-13。范围：冻结 Phase 5 实验计划；按用户决定用同伴 LoRA adapter 作为 M3；重跑 P6 零样本；准备 490 条批量实拍公式和 Web 标注平台；实现 Web 实验看板；用户确认后完成 E1 官方 test。2026-12-12 已导入 490 张实拍照片并完成 E2（M1/M2/M3 主表 + seed7 E2-AUX 附录）；E3 未运行；E5 合成退化已完成（200 条 × 7 条件，21/21 run）。

## 1. 用户决定与范围

| 项目 | 决定 |
| --- | --- |
| M3 LoRA | 不再自己训练；直接使用 `checkpoints/qwen3vl_lora/phase4-cv-bundle/` 同伴 adapter，作为项目 M3 |
| P6 零样本 | 重跑一次；同时把 `image_min_pixels` 从 1024 对齐到 65536，与 adapter 训练/推理一致 |
| photo_test | 主采集改为 490 条清单（7 人 ×70），按编号收图；Web 标注平台保留为单条修补工具 |
| 官方 test | 先完成计划、脚本和看板；**不启动**，等待用户确认 |
| seed7 | 保持辅助对照，不进 M1/M2/M3 主表 |

M3 的公平性边界不变：adapter 训练用 8,194/441 随机划分，本仓库 val884 中 827 张在它的训练池；因此**不能用 val884 评价 M3**。官方 test 未参与其训练，E1 的官方 test 结果可用，但必须标注“同伴外部 adapter、非本仓库训练”。

## 2. 实验计划

已生成 [results/experiment_plan.json](../../results/experiment_plan.json)，生成脚本为 [scripts/build_experiment_plan.py](../../scripts/build_experiment_plan.py)。

- `status`: `FROZEN_PENDING_TEST_CONFIRMATION`
- `official_test_started`: `false`
- `requires_user_confirmation`: `true`
- M1/M2/M3 的 checkpoint/config/SHA、数据 fingerprint、prompt、decode、指标版本；
- E1–E7 的 P0/P1/P2 与状态；
- E4 `BLOCKED`：没有本仓库 25% LoRA adapter；
- E2 已完成：490 张照片，M1 16.73%、M2 62.45%、M3 83.67%；seed7 附录 6.33%；
- 预检 run：`phase5-vlm-zero-p6-val884`。

计划 SHA 在 JSON 的 `plan_sha256` 字段中；重新生成会改变 SHA，正式 test 启动后不再修改模型/prompt/预处理/decode。

## 3. P6 零样本重跑

配置变更：

- [configs/vlm_zero.yaml](../../configs/vlm_zero.yaml) 与 [configs/vlm_shared.yaml](../../configs/vlm_shared.yaml) 的 `image_min_pixels` 改为 `65536`；
- prompt 仍为 P6（`vlm-zero-prompt-v2-p6`）；
- 与 [configs/vlm_lora.yaml](../../configs/vlm_lora.yaml) 的 prompt 文本和图像预算一致；
- 新增单测断言 zero/LoRA 的 `image_min_pixels`、`image_max_pixels` 相等。

命令：

```bash
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src \
  envs/cv-vlm/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model qwen3vl_zero --config configs/vlm_zero.yaml \
  --artifact .cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17 \
  --device cuda:0 --split val --purpose frozen_eval \
  --output results/runs/phase5-vlm-zero-p6-val884 --warmup 1 --timeout 180
```

运行前先 `scripts/stop_demo.sh` 释放 GPU 0；GPU 1 为他人 vLLM，未触碰。日志在 `reports/phase5/vlm-zero-p6-val884.log`，评分日志在 `reports/phase5/vlm-zero-p6-score.log`。

实际结果（884/884）：

| 指标 | P6 + 65536（本次） | P4 + 1024（Phase 3 历史） |
| --- | ---: | ---: |
| Norm-EM | **54.52%** | 55.43% |
| Raw EM | 6.56% | 5.32% |
| SER / NED | 9.45% / 9.47% | 7.69% / 9.22% |
| render rate | 99.77% | 99.89% |
| failure rate | 0.23%（1 TRUNCATED / 1 INVALID_FORMAT） | 0.11% |
| p50 / p95 | 534.3 / 1683.0 ms | 491.1 / 1658.2 ms |

prompt 和图像预算同时变化，**不能把 54.52% vs 55.43% 当作 prompt 的单变量结论**；它只说明当前 P6 配置在 val884 上的真实水平。P6 run 完成后只修改了配置注释，语义键未变；正式 test 使用当前配置。

## 4. photo_test 公式库与标注平台

### 4.1 490 条主清单

[data/photo_test/formulas_490.json](../../data/photo_test/formulas_490.json) 和
[docs/photo_test_490.md](../../docs/photo_test_490.md)：

- 490 条唯一公式，7 名组员各 70 条（编号 1–70、71–140、……、421–490）；
- 从 CROHME 官方 **train** 的唯一 `latex_target` 中抽取，按结构 shape 去重
  （变量名/数字归一化），每个 shape 只保留一条；未使用官方 test 图片或标签；
- 7 类各 70 条：分式与分式运算、根式与幂、上下标与求和/积分、上标与指数、
  下标与基础方程、复杂嵌套、基础表达式与不等式；
- 每条公式都通过 `analyze_latex`，且 token 全部在 BTTR 冻结词表内；
- 全部为单行公式；训练 manifest 中 `matrix` 标签 0、`\begin`/`cases`/`\\`/`\cr`
  均为 0，BTTR 词表也没有矩阵 token，因此主 490 不包含多行/矩阵；
- 多行/矩阵只放在可选诊断附录 [photo_test_multiline_diagnostic.md](../../docs/photo_test_multiline_diagnostic.md)，
  不混入主指标；
- 2026-12-08 质量审计：用户指出的
  `\gamma^{5}=\gamma^{0}\gamma^{1}\gamma^{2}\gamma^{3}` 确实是官方 train 标签
  `crohme_officialtrain_formulaire031-equation043`。CROHME 标签不保证数学正确；
  已人工 blocklist 5 条明显误导/错误公式（含 gamma5、两个 false identity），
  替换为其他 train 公式，仍保持 490 条/490 shape；blocklist 记录在
  `formulas_490.json.quality_blocklist`；
- 组员按编号命名照片为 `1.png` … `490.png`，每人交一个 zip；服务器用
  [scripts/import_photo_test_490.py](../../scripts/import_photo_test_490.py) 批量导入，
  校验每号恰好一张图，生成 manifest、独立 fingerprint 和 canonical PNG。

### 4.2 Web 标注平台（补充工具）

新增 `实拍标注` 页签（`PhotoTestAnnotator`）：

- 预置 120 条公式，适合个别照片重拍/替换；
- 120 条公式列表，按待上传/已上传/已通过/需重拍筛选和搜索；
- 每条公式 KaTeX 预览、类别/标签、编号；
- 上传一张 PNG/JPEG/WebP（≤10 MB），可替换、删除；
- `writer_id` 匿名编号、备注、拍摄条件（光线/角度/背景/笔色）；
- “标记通过”后才进入导出；
- 一键导出并冻结 `data/manifests/photo_test.jsonl`，同时写 `data/photo_test/fingerprint.json`；
- 导出只包含 `approved`，至少需要 1 条；重复导出需确认覆盖。
- 主采集已改用 490 条批量清单，本平台不再是主流程。

### 4.3 数据边界

- `data/photo_test/formulas.json` 是 120 条平台目录；`formulas_490.json` 是主清单；
- `photo_formulas` / `photo_samples` 存 app DB，平台导出/批量导入后才是实验数据；
- 导出/导入复制图片到 `data/processed/images/photo_test/`，计算
  `sha256`、`pixel_sha256`、`phash`、`tags`、`token_count`；
- **不修改 Phase 1 主 fingerprint**：`photo_test` 使用独立
  `data/photo_test/fingerprint.json`，`frozen_manifest(root, "photo_test")` 走独立分支。
  这样新增照片不会让 Phase 2/3 历史 run 的 `dataset_sha256` 失效。

## 5. 实验看板

新增 `实验看板` 页签（`ExperimentDashboard`），每 3 秒刷新。

已完成结果：

- `results/runs/**/scored/metrics.json` 汇总表：run/model/split/Norm-EM/Raw EM/SER/NED/p50/n；
- 主结果条形图（同一蓝色系列，标签区分 run）；
- BTTR 训练曲线：train loss 与 val metric 分两张图（不使用双 y 轴）；
- 训练 run 的 status/epoch/step/best/更新时间。

实时监控：

- 扫描 `results/runs/**/run_meta.json` 与 `predictions.jsonl` 行数，显示已完成/总数、错误数、p50、运行/停滞状态；
- 扫描 `checkpoints/bttr/*/steps.jsonl`、`summary.json`，显示训练进度；
- `nvidia-smi` GPU 显存/利用率；
- Web 识别队列 active 数；
- 计划状态卡片（E1–E7）按已完成/运行中/阻塞推导。

API：

```text
GET /api/v1/experiments/dashboard
GET /api/v1/experiments/live
GET /api/v1/photo-test/formulas?status=&q=
GET /api/v1/photo-test/stats
POST /api/v1/photo-test/formulas/{id}/photo
PATCH /api/v1/photo-test/samples/{id}
DELETE /api/v1/photo-test/samples/{id}
POST /api/v1/photo-test/export
GET /api/v1/photo-test/manifest
```

## 6. 实际验证

| 验证 | 结果 |
| --- | --- |
| `pytest -q`（cv-eval，项目 Node） | 59 passed, 2 skipped |
| `pytest -q tests/web/test_web_api.py`（cv-web） | 11 passed |
| 前端 `npm run typecheck` | 通过 |
| 前端 `npm run build` | 通过（chunk 675.81 kB，仅提示） |
| 真实 API：photo-test stats | 平台目录 120 条，pending 120；主清单 490 条已生成 |
| 真实 API：上传/通过/删除 smoke | 201 → approved → 删除后 pending 120 |
| 真实 API：dashboard | E1 完成后读取 16 个 run（9×E1 + 3×E1-AUX + P6 + 3 历史）、2 个训练 run；计划状态 E1–E7；证据 [web-dashboard-annotation.json](../../reports/phase5/web-dashboard-annotation.json) |
| `phash` 纯 Python 实现 | 与 `prepare.py` 的 numpy 结果逐样本一致 |
| 490 条公式清单 | 490 条唯一、490 个结构 shape、7×70、7 类各 70；全部通过 `analyze_latex`、词表 OOV 0、KaTeX 490/490 |
| 490 Markdown/PDF | 每条公式用 `$$...$$` 包裹；预渲染 HTML/PDF，Chrome 打印 490 条（`docs/photo_test_490.{md,html,pdf}`） |
| 490 zip 导入 smoke | 490 张合成图 → manifest 490、writer 7×70、fingerprint 可被 `frozen_manifest` 读取 |

## 7. E1 官方 test 结果（2026-12-08）

指标定义与例子见 [metrics.md](../report/metrics.md)：Norm-EM 是规范化精确匹配（主指标），
Raw EM 是原始字符串精确匹配（主要看格式），SER/NED 是部分正确的错误程度，
Render/Failure 是输出合法性与失败比例，p50/p95 是单卡 batch=1 时延。

E1 全部 9 个 run 完成，3,332 条/模型，无缺失；raw predictions、run_meta、scored
均在 `results/runs/phase5-e1-*/`。汇总脚本为
[scripts/summarize_phase5.py](../../scripts/summarize_phase5.py)，输出
`results/summary/main_results.{json,csv}`。

| 模型 | test2014 | test2016 | test2019 | 合并 3,332 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 28.95% | 24.35% | **28.57%** |
| M2 Qwen 零样本 P6 | 56.39% | 50.13% | 51.04% | **52.31%** |
| M3 Qwen LoRA（同伴 adapter） | 66.53% | 59.81% | 60.80% | **62.15%** |

配对 bootstrap（2,000 次，按 sample_id，95% CI）：

| 对比 | 差值 | 95% CI |
| --- | ---: | --- |
| M2 − M1 | +23.74 pp | [21.94, 25.60] |
| M3 − M1 | +33.58 pp | [31.75, 35.47] |
| M3 − M2 | +9.84 pp | [8.40, 11.44] |

补充指标：

| 模型 | Raw EM | SER | NED | Render | Failure | p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 | 28.57% | 27.05% | 26.61% | 92.95% | 7.05% | 212–308 ms |
| M2 | 5.04% | 11.97% | 11.22% | 99.61% | 0.36% | 525–678 ms |
| M3 | 0.12% | 8.71% | 8.03% | 99.88% | 0.09% | 883–1184 ms |

解读：

- 官方 test 上 **M3 > M2 > M1**，三个 split 方向一致；M3 的 Norm-EM 比 M2 高约 10.9 pp。
- M1 的 Raw EM 等于 Norm-EM，因为 BTTR 输出通常没有外层包装；M2/M3 的 Raw EM
  很低，主要是 `$...$`/空格/格式差异，规范化后差距缩小；报告主指标用 Norm-EM。
- M1 render 92.95%、failure 7.05%，明显差于两个 Qwen 模型；BTTR 的失败包含
  不可渲染/截断输出。
- M3 是同伴 adapter，不是本仓库训练；官方 test 未参与其训练，因此 E1 可用，
  但本仓库 val884 不可用，E4 `BLOCKED`。不能把 M3 的 62.15% 说成本仓库训练的
  LoRA 结果，只能说是“同一 base + 同伴 adapter”的评测结果。
- **不能把 E1 的 62.15% 与 P6 val 的 54.52% 直接比较**：split 不同；test 上 M3
  也不是用本仓库 val 选出的。
- 单 seed、单次评测；bootstrap CI 只反映抽样不确定性，不覆盖训练 seed 方差。

M1 与同伴 seed7 的关系：用 `configs/bttr_seed7_eval.yaml`（canonical 图不做
partner 二值化）复跑 E1-AUX，得到 test2014/2016/2019 =
33.27%/31.82%/29.61%，合并 **31.45%**，与同伴外部报告一致；我方 M1 为
33.27%/28.95%/24.35%（合并 28.57%）。seed7 在 test2016/2019 更高，
差异可能来自训练数据量、epoch/有效 batch、随机划分与选模；seed7 只放附录，
不替换 M1 主表。证据 `results/runs/phase5-aux-*`、`results/summary/aux_results.json`。

## 7.1 失败归因（E1）

已完成 9 个 E1 run 的逐样本失败分析：

- 报告：[failure_analysis.md](../report/failure_analysis.md)
- 汇总：`results/summary/error_analysis.json`
- 逐样本：`reports/phase5/error_cases.csv`（5,264 条错误）
- 脚本：`scripts/analyze_phase5_failures.py`

要点：

- M2 有 34/3,332 个失败只由严格命令别名解释，229 个由广义结构诊断
  （`\left/\right`、单 token 花括号）解释；M3 为 0/37，M1 为 0/16。
  `\le` 是 `\leq` 的别名（≤），严格小于是 `\lt`；`\ldots`/`\cdots` 不同，
  不合并。当前官方 v2（层 A）M2 52.31%、M3 62.15%；层 B 诊断 M2 58.16%、
  M3 63.27%；
  BTTR 28.57%→29.05%。
- 真实重灾区：integral_sum、subscript、nested、长公式（≥30 token）、
  上下标附着（`^`↔`_`）、大小写/近形符号（`X/x`、`C/c`、`n/m`）、Greek/Latin 混淆。
- M2 与 M3 共同失败 1,055 条；M3 单独正确 534 条，M2 单独正确 206 条。
- 截断不是主因：M2 2/3,332、M3 1/3,332 触发 `finish_reason=length`。
- 不能拿 E1 test 失败调 prompt；任何候选优化必须先在 val884 选，再在新冻结 test
  或 E2 上验证。候选方向见失败分析报告。

## 7.2 层 A 评分与 hard-case 评估

- 2026-12-10 按用户要求实现层 A `latex-v2-strict`（严格命令别名）并重跑全部
  run 的 score；v1 备份在 `scored-v1/`。当前官方 E1：BTTR 28.57%、
  Qwen 零样本 52.31%、LoRA 62.15%；P6 val 54.52%，P4 零样本 v2 55.43%。
- 层 B（`\left/\right`、单 token 花括号）仍只是广义诊断，不替代主表。
- hard-case 采样已完成（不训练）：`data/hard_cases/` 3,453 训练候选、212 hard dev、
  229 general dev；adapter 训练集已覆盖 3,368/3,453（92.5%），仅 85 条未见。
- 评估结论：[hard_case_evaluation_plan.md](../report/hard_case_evaluation_plan.md)。
  不建议直接训练；如果试，只能做受控 pilot，先在 hard_dev/general_dev 上过
  go/no-go，再考虑 E2；不能使用官方 test 调参。

## 8. E1 启动记录

用户确认后执行：

```bash
scripts/stop_demo.sh
CONFIRM=E1 scripts/run_phase5_e1.sh
```

第一次启动因 `PYTHONPATH` 只含 `src`、没有 `third_party/BTTR`，BTTR runner
报 `ModuleNotFoundError: No module named 'bttr'`；空的 `phase5-e1-bttr-test2014`
目录已删除，脚本补上 `third_party/BTTR` 并对 run/score 增加显式失败退出后重启。
该失败没有产生有效预测，不计入结果。

E1 完成后计划状态更新为 `E1_COMPLETE`，`official_test_started=true`；看板可看
每个 run 的指标和 raw predictions。API 以无 worker 模式在 8110 运行；识别页
的四个模型此时显示 unavailable，E1 结束后再启动完整 demo。

## 9. 未完成与风险

- **E1-AUX 已完成**：seed7 合并 31.45%，只进附录，不替换 M1。
- **E2 已完成**：490 张照片（7 位成员各 70）；主表 M1 16.73%、M2 62.45%、M3 83.67%；seed7 附录 6.33%，详见 [E2 报告](../report/e2_photo_test_results.md)。
- **E3 未运行、E5 已完成**：结构/长度分组和失败案例人工复核尚未做；E5 200×7 已完成并写入报告。
- **E4 `BLOCKED`**：没有本仓库 LoRA 训练；不使用 25% adapter。
- **结构 ExpRate**：官方 SymLG 全量映射未做；报告中明确 `NOT_RUN` 或覆盖率不足。
- **M3 provenance**：同伴 adapter、训练划分不同；报告必须披露。
- **单 seed**：主表不夸大统计显著性；bootstrap 只覆盖样本抽样。
- **看板**：文件轮询 3 s；E5 的 21 个 run 已可查看条件图；E3 仍待人工复核。

## 10. 下一步

1. 完成 E1-AUX 并记录附录表；
2. 运行 E3 结构/长度分组与失败案例抽样；
3. E5 合成退化已完成（见 §14；P1）；
4. 490 张照片已导入 photo_test（2026-12-12），确认后运行 E2；
5. 生成 `results/summary`、`docs/report/experiment_findings.md`；
6. 结果冻结后进入 Phase 7 报告/PPT/讲稿。

## 11. 2026-12-12 photo_test 导入与冻结

用户收齐 7 个压缩包，放在 `data/photo_test/photo_zips/`；每包 70 张，文件名按公式编号。
实际执行（exit 0）：

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_490.py \
  --zip data/photo_test/photo_zips/1-70.zip \
  --zip data/photo_test/photo_zips/71-140.zip \
  --zip data/photo_test/photo_zips/141-210.zip \
  --zip data/photo_test/photo_zips/211-280.zip \
  --zip data/photo_test/photo_zips/281-350.zip \
  --zip data/photo_test/photo_zips/351-420.zip \
  --zip data/photo_test/photo_zips/421-490.zip
```

产物：

| 产物 | 结果 |
| --- | --- |
| `data/manifests/photo_test.jsonl` | 490 行，`photo_test_0001`…`photo_test_0490` |
| `data/processed/images/photo_test/` | 490 个 canonical PNG，约 160 MB |
| `data/photo_test/fingerprint.json` | count 490；manifest SHA `84861f986a879c91dc6ada2b0960f948acdd852c4d1aa3f2deb89df816f5f1d8` |
| 成员分布 | member1–member7 各 70 |

机器可读的导入/QA 证据：[reports/phase5/photo_test_import.json](../../reports/phase5/photo_test_import.json)。

校验结果：

- 编号 1–490 无缺失、无重复、无越界；无多余文件；
- 490/490 图片可解码，`frozen_manifest(root, "photo_test")` 与 `load_image()` 全部通过；
- 无空白图（灰度 std ≥ 8）、无完全重复的 SHA/pixel SHA/phash；phash 距离 ≤4 的近似重复对为 0；
- 公式编号与照片内容抽查一致（如 #1 `uv=-5/9`、#52 积分、#141 `\cos x\leq...`、#490 `\sin(nx)=0`）；
- 官方 CROHME fingerprint 未变；train 7951 / val 884 / test2014 986 / test2016 1147 / test2019 1199 均可加载；
- 图片尺寸 160×78 至 2594×951，个别长条裁切（2 张宽高比 >8），不影响清单有效性，但可能影响识别。

E2 入口（仍受显式确认门控）：

```bash
CONFIRM=E2 scripts/run_phase5_e2.sh
```

运行环境检查：checkpoint、Qwen snapshot、LoRA adapter、三个 config 均存在且 SHA 匹配；
GPU 0 当前有他人 vLLM（约 48 GB/卡、33 GB free、util 100%），脚本的 15 GB free 门限通过，
但 E2 会与对方共享 GPU，速度会变慢；不得终止他人进程。

8110 的 API 已重启并读取新 manifest：`data.photo_test=490`，E2 看板状态为 `COMPLETED`（3/3），E2-AUX 为 `COMPLETED`（1/1）。快照见 [web-dashboard-e2-complete.json](../../reports/phase5/web-dashboard-e2-complete.json)。
识别 worker 未启动，因此 Web 识别页仍可能显示 `unavailable`；这不影响 E2，E2 直接加载模型。
E2 于用户确认后按 frozen_eval 运行；没有使用 `--purpose smoke`，没有在 photo_test 上调参。

E2 的 M1 使用 `configs/bttr_photo.yaml`（`binarize: always`、`max_width: 450`），与 E1 M1 的
`configs/bttr.yaml` 不同；这是为真实照片保留的 E2 profile，不针对 photo_test 调参。
M2/M3 与 E1 使用相同 config、prompt、图像预算和 decode。报告必须披露该差异。

### 11.1 预处理核查：BTTR 二值化与 VLM 原图

- 数据层统一：导入时已做 EXIF 方向校正、RGB 转换、canonical PNG；不裁剪、不缩放到统一尺寸、不做全局二值化。
- M1 BTTR：`bttr_web.yaml` 使用 `binarize: auto`，照片类图像做背景归一化 + Otsu，输出黑底白字，并限制 `max_width=450`。
- M2/M3 Qwen：保持 RGB 原图，仅由 processor 按 65,536–262,144 像素预算等比缩放；不做二值化。
- **已确认的处理**：用户确认后，E2 的 M1 改用 `binarize: always`（`configs/bttr_photo.yaml`），490 张全部走背景归一化 + Otsu + `max_width=450`；VLM 仍保持 RGB，不二值化。原因：`auto` 会把 93/490 张高对比照片判为“已二值化”，其中 37 张宽度 >450，不会走 `max_width`。
- 内部验证（不使用 photo_test）：16 张 val 干净图 + 16 张照片模拟，`auto` 与 `always` 的 BTTR exact 均为 **9/16 clean、9/16 photo**，逐样本结果一致；证据 [preprocess_ablation_auto_vs_always.json](../../reports/phase5/preprocess_ablation_auto_vs_always.json)。视觉抽查显示 `always` 对低 midtone 照片更干净且统一缩放到 450 宽。
- Web 的 `configs/bttr_web.yaml` 仍保持 `auto`，避免改变已有 Web 行为和 canonical CROHME 路径；E2 仅使用 `configs/bttr_photo.yaml`。

## 12. 2026-12-12 E2 启动（4 个模型）

用户确认后，E2 于 2026-12-12T08:51:30Z 左右启动：

```bash
CONFIRM=E2 GPU_ID=0 \
  MODELS="bttr qwen3vl_zero qwen3vl_lora bttr_seed7" \
  scripts/run_phase5_e2.sh
```

冻结的预处理：

| 模型 | config | 预处理 |
| --- | --- | --- |
| M1 BTTR | `configs/bttr_photo.yaml` | **`binarize: always`**，全部 490 张背景归一化 + Otsu + `max_width=450` |
| M2 Qwen 零样本 | `configs/vlm_zero.yaml` | RGB，不二值化 |
| M3 Qwen LoRA | `configs/vlm_lora.yaml` | RGB，不二值化 |
| E2-AUX seed7 | `configs/bttr_seed7.yaml` | 同伴预处理：边缘极性、单行高 100、全局 Otsu |

选择 `always` 的依据：`auto` 会把 93/490 张高对比照片视作已二值化，其中 37 张宽度 >450 不会
限宽；内部 16 张 val + 16 张照片模拟上 `auto`/`always` 结果均为 9/16 clean、9/16 photo，
逐样本一致。`always` 使 490 张走同一 BTTR 照片路径。证据见
[preprocess_ablation_auto_vs_always.json](../../reports/phase5/preprocess_ablation_auto_vs_always.json)。

运行 ID：

```text
phase5-e2-bttr-photo_test
phase5-e2-qwen3vl_zero-photo_test
phase5-e2-qwen3vl_lora-photo_test
phase5-e2-bttr_seed7-photo_test   (E2-AUX, appendix)
```

日志：`reports/phase5/<run_id>.log` 与 `reports/phase5/phase5-e2-master.log`。
计划 SHA 冻结为 `0de1ca40c31a580182f97a7a453a606fbaf5d89f9a848a0b51e3a4865a61c8b0`。
状态：`RUNNING`；结果尚未产生，完成后回填 metrics。

### 12.1 E2 主实验完成（3 个主模型）

E2 主实验 3 个 run 已于 2026-12-12 完成并评分，每个 490/490 条：

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 16.73% | 0.00% | 48.93% | 42.81% | 85.10% | 15.10% |
| M2 Qwen 零样本 | 62.45% | 8.78% | 6.44% | 7.03% | 99.80% | 0.20% |
| M3 Qwen LoRA | 83.67% | 83.67% | 2.15% | 2.39% | 100.00% | 0.00% |

M1 失败码：`UNBALANCED_BRACES=72`、`RENDER_SYNTAX=1`、`TRUNCATED=1`。
M3 全部 490 条 renderable，无 failure。

seed7 第一次运行在 295/490 处因上一个会话结束被中断；已用 `--resume` 恢复并完成
490/490、已评分：**Norm-EM 6.33%**、Raw EM 0、SER 126.96%、NED 62.46%、
render 68.57%、failure 33.06%。失败码：`UNBALANCED_BRACES=150`、`TRUNCATED=8`、
`RENDER_SYNTAX=4`；宽度 >1200 时 failure 53.23%。原因是同伴 `partner` 预处理
只在宽高比 ≥3 时缩到高 100，本数据大量 2–3 宽高比大图未缩放。seed7 只作为
E2-AUX 附录，不进入主表。
完整报告：[docs/report/e2_photo_test_results.md](../report/e2_photo_test_results.md)。
机器可读分析：`results/summary/e2_photo_test_results.json`、`results/summary/e2_photo_test_results.csv`、
`reports/phase5/e2_error_cases.csv`。

## 13. 2026-12-12 test-only 210 条公式清单

为回应“当前 490 条全部来自训练公式”的偏差，新增了一个**独立的 210 条补充测试清单**，
不替换当前 `photo_test`，也不导入图片、不运行模型：

- 来源：CROHME 官方 `test2014/test2016/test2019` 标签；
- 排除：adapter `train/val/dev_prompt` 与本仓库 `train/val` 标签；
- 过滤：多行/矩阵（`\begin`、`\end`、`matrix`、`cases`、`array`、`aligned`、
  `multline`、`substack`、`\\`、`\cr` 等）、BTTR 词表外 token、6–35 token、
  解析失败、质量 blocklist；
- 去重：按结构 shape（含单 token 花括号归一化）去重；
- 平衡：7 位成员各 30 条；7 个类别各 30 条；
- 校验：210/210 KaTeX renderable；与 adapter train/val/dev、本仓库 train/val、
  当前 490 条公式的标签重叠均为 **0**。

产物：

```text
data/photo_test/testonly_210/formulas.json
docs/photo_test_testonly_210.md
docs/photo_test_testonly_210.html
docs/photo_test_testonly_210.pdf
reports/phase5/photo_test_testonly_210_qa.json
scripts/generate_photo_test_210_testonly.py
scripts/render/photo_test_210_pdf.mjs
```

用途：将来按 `1.png` … `210.png` 采集照片后，作为**训练公式不相交**的 E2-B
补充测试；与 E1 共享官方 test 公式标签分布，因此不能声称与 E1 完全独立，
也不能用于调参。

## 14. 2026-12-12/13 E5 合成退化（完成）

在 E1/E2 完成后新增 E5：从冻结的 `test2019` manifest 按 gold 结构分层抽取
200 条源公式，生成 7 个条件（clean、blur-light/heavy、rotate-light/heavy、
illumination-light/heavy），三个主模型各跑 200 条。选择只看结构/长度，
不看模型输出；变换参数先在 `val` 的 6 条上做可读性校准并冻结，test 不再调参。
M1 使用与 E1 相同的 `configs/bttr.yaml`（legacy 反转）；M2/M3 使用 E1
相同 prompt/decode。200×6 个退化副本是重复测量，不按独立 N 统计。

产物与命令：

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/calibrate_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/build_e5_degradation.py --n 200 --seed 42
CONFIRM=E5 scripts/run_phase5_e5.sh          # 仅 GPU 0；已有 scored 会跳过
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e5_completeness.py
```

数据：`data/e5/<condition>/`（每条件独立 manifest/fingerprint，sample_id 对齐）；
汇总：`results/summary/e5_degradation_results.{json,csv}`；
报告：`docs/report/e5_degradation_results.md`、主报告 §8.1。
状态：**完成**；`check_e5_completeness.py` 通过（3 模型 × 7 条件 × 200 条，1,400
source-condition pairs）。21 个 run 全部有 `predictions.jsonl`、`run_meta.json`、
`scored/metrics.json` 和 200 条 `sample_metrics.jsonl`。

| 条件 | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: |
| clean | 25.50% | 54.00% | 65.50% |
| blur-light | 21.50% | 57.00% | 65.00% |
| blur-heavy | **3.50%** | 56.50% | 66.00% |
| rotate-light | 26.00% | 55.00% | 66.50% |
| rotate-heavy | 25.00% | 54.00% | 68.00% |
| illumination-light | 25.00% | 55.50% | 67.00% |
| illumination-heavy | **6.50%** | 53.00% | 64.00% |

M1 的 blur-heavy 与 illumination-heavy 配对 Δ 分别为 −22.0 pp（[−28.0,−16.5]）
和 −19.0 pp（[−25.0,−13.5]）；M2/M3 全部条件 95% CI 含 0。详细结构/失败分析见
`docs/report/e5_degradation_results.md`。
