# Phase 5｜统一评测、实验看板与 photo_test 标注准备

日期 2026-12-07 至 2026-12-14。范围：冻结 Phase 5 实验计划；按用户决定用同伴 LoRA adapter 作为 M3；重跑 P6 零样本；准备 490 条批量实拍公式和 Web 标注平台；实现 Web 实验看板；用户确认后完成 E1 官方 test。2026-12-12 已导入 490 张实拍照片并完成 E2（M1/M2/M3 主表 + seed7 E2-AUX 附录）；E3 自动分组+reviewer1 单人复核 104/104 完成（双人待补）；E5 合成退化已完成（200 条 × 7 条件，21/21 run）；2026-12-14 E2-B 210 条训练公式不相交实拍完成（M1 17.62%、M2 60.00%、M3 73.33%）。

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
- E4 初始 `BLOCKED`：没有本仓库 25% LoRA adapter；§17 已更新为探索性 25% smoke 通过、正式未跑；2026-12-17 同伴交付 E4-25 adapter，2026-12-17/18 已完成核查与统一评测（见 §19）；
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
  但本仓库 val884 不可用，E4 初始 `BLOCKED`；§17 已补探索性 25% smoke。不能把 M3 的 62.15% 说成本仓库训练的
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
- **E3 自动分组+reviewer1 单人复核完成、E5 已完成**：E3 第二 reviewer/双人仲裁待补；E5 200×7 已完成并写入报告。
- **E4-25 探索性单臂已完成**：外部同伴按冻结输入包完成 3 epoch 训练并交付（§19）；无 100% 受控臂，结果仅作探索性固定预算比较。
- **结构 ExpRate**：E1 已补官方 SymLG 全量评测（冻结预测；gold-LaTeX 口径，见 §16）；E2/E2-B 与 E4-25 选中 epoch3 已补 SymLG；E5 仍只报告 Norm-EM，不能把其他实验的 SymLG 结果外推到 E5。
- **M3 provenance**：同伴 adapter、训练划分不同；报告必须披露。
- **单 seed**：主表不夸大统计显著性；bootstrap 只覆盖样本抽样。
- **看板**：文件轮询 3 s；E5 的 21 个 run 已可查看条件图；E3 reviewer1 已单人复核 104/104，双人复核待补。

## 10. 下一步

1. 完成 E1-AUX 并记录附录表；
2. E3 结构/长度分组与固定 seed 抽样已完成；补第二 reviewer/双人仲裁；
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

## 15. 2026-12-13 E3 结构/长度分组与失败复核（自动完成；reviewer1 单人 104/104）

E3 复用 E1/E2 冻结预测，不重新推理、不修改指标。结构按 gold 多标签
（fraction/root/superscript/subscript/integral_sum/nested/plain；matrix N=0）；
长度主表用 train 7,951 条的 tertile（短 ≤8、中 9–19、长 ≥20），旧绝对分组保留 CSV。
E1 合并 test14/16/19；E2 按 writer/category/tag/length 分组。

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e3.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e3.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e3.py
```

产物：

```text
results/summary/e3_group_metrics.json / .csv   408 group rows
results/summary/e3_error_auto.csv             6,361 errors (E1 5,230 + E2 1,131)
results/summary/e3_review_summary.json
reports/phase5/e3_manual_review.csv           104 sampled cases
reports/phase5/e3_manual_review_web.csv       reviewer1 104/104 export
results/summary/e3_review_results.json         human single-review stats
reports/phase5/e3_review_packet.html
reports/phase5/e3_review_decisions.json
reports/phase5/e3_e1_structure.png / e3_e1_length.png
reports/phase5/e3_e2_structure.png / e3_e2_length.png
reports/phase5/e3_error_types.png / e3_cross_model.png
reports/phase5/e3_e2_error_sheet.png / e3_e2_qa_sheet.png
docs/report/e3_failure_review.md
```

结果摘要：E1 的 integral_sum/subscript/nested 最低；长公式（≥20）M1/M2/M3 为
9.12%/38.39%/52.21%。E2 的 M3 writer 范围 75.7%–95.7%，M2 45.7%–74.3%，
M1 4.3%–28.6%。E1 中两个 VLM 都错、M1 对仅 96 条，两个 VLM 都错 1,055 条。

复核：固定 seed **20261213** 抽 104 条（E1 错误 30、E2 错误 40 含 seed7、
跨模型 20、E2 正确 QA 14）。reviewer1 已完成 **104/104**。70 条错误样本人工标签：
substitution 58、structure 30、extra 27、missing 22、invalid 10、other 1；自动/人工
完全一致 55/70。上下标 27 candidate/2 confirmed，分母范围 11 candidate/2 confirmed，
无“擅自化简/纠正”confirmed。5 条 M2 样本被人工判为仅花括号/布局差异
（`e3-0045/0050/0096/0099/0101`），但 5/70 只是抽样描述。E2 的 54 条抽样图像
均未见 data issue。当前 `human_single_reviewer_completed`、`human_reviewed=true`
（reviewer1）、`two_person_reviewed=false`、第二 reviewer `pending`；未做 Cohen's kappa。
自动分组 PASS，单人复核完成，仍不能标“双人完成”。

Web 复核入口：`?view=e3`（顶部“E3 复核”）。页面展示 E3 分析表/图，并对 104 条抽样提供
图片、Gold、M1/M2/M3、自动标签、error type/特殊标记/data issue/notes 表单；保存写入
`data/app/cogniverse.sqlite3` 的 `e3_reviews` 表，不覆盖原始 CSV。右上角可导出当前
reviewer 的合并 CSV；第二 reviewer 换 reviewer 名称即可复用同一表单。

## 16. 2026-12-13 E1 官方 SymLG 结构 ExpRate（冻结预测，不重新推理）

目标：补上 E1 的官方结构指标。使用缓存中的官方 `convert2symLG/tex2symlg` 和
LgEval `evaluate`，把 gold caption LaTeX 与冻结预测 LaTeX 转成符号标签图；gold 与
预测都按共享 tokenizer 重排为“token 间一个空格”，避免 `6 4 6`/`646` 的节点切分
差异。预测使用 `raw_output`，不使用会合并相邻符号的 `latex_pred`。

```bash
.cache/phase1/official/.venv/bin/python scripts/evaluate_structural_exp_rate.py --jobs 8
.cache/phase1/official/.venv/bin/python scripts/check_structural_exp_rate.py
PYTHONPATH=src .cache/phase1/official/.venv/bin/python scripts/summarize_phase5.py
```

首跑发现官方 `update_nodeTags.py` 对 `mml2lg.pl` 写出的非 UTF-8 字节会整 shard
崩溃（Qwen test2016 丢 226 个文件）。在 worker converter 副本中把读取/写入改为
`encoding='utf-8', errors='replace'` 后重跑，Qwen test2016 覆盖 1,142/1,142；该补丁
只影响非法字节，不改变图比较逻辑。脚本已内置该补丁。

产物：

```text
results/summary/structural_exp_rate.json
results/summary/structural_exp_rate.csv
results/summary/structural_exp_rate_samples.csv
results/summary/structural_exp_rate_conversion_failures.csv
reports/phase5/structural_exp_rate.md
reports/phase5/structural_exp_rate.log
scripts/evaluate_structural_exp_rate.py
scripts/check_structural_exp_rate.py
docs/report/structural_exp_rate.md
```

口径：`ExpRate = LgEval FILES / Structure + Classes (*Final)`；`Structure` 行单独作为
仅结构率。gold 是官方 caption LaTeX（BTTR 数据包无 test InkML/LG），因此这是
gold-LaTeX SymLG 协议；test2016/test2019 各有 2 条 gold caption 无法转换，官方分母
为 1,145/1,197。E2/E5 仍只报告 Norm-EM。

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 29.61% | 25.15% | **29.09%** |
| M2 Qwen 零样本 | 64.60% | 58.25% | 59.31% | **60.52%** |
| M3 Qwen LoRA | 66.73% | 61.92% | 63.16% | **63.79%** |

仅结构率（忽略符号类别）：

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 51.42% | 47.07% | 43.19% | **46.97%** |
| M2 Qwen 零样本 | 82.96% | 80.96% | 82.79% | **82.21%** |
| M3 Qwen LoRA | 83.87% | 85.15% | 82.54% | **83.83%** |

`check_structural_exp_rate.py` PASS：9 个 model/split、9,996 条逐样本行、253 条
无效/转换失败记录。9 个 model/split 的“仅 Norm-EM”均为 0，即所有 Norm-EM 正确
样本也都 SymLG 正确；官方率比 Norm-EM 高出的部分全部来自 `q_t`/`q_{t}`、`$...$`、
`\left...\right`、`\ ` 等格式等价写法。M1/M2/M3 合并官方率分别比 Norm-EM 高
0.52/8.21/1.64 pp；不能把这解释为符号识别提升。

## 17. 2026-12-13 E4-0 准备（探索：新训 25% + M3 参考）

用户确认 E4 先做**探索性单臂**：只新训 25% adapter，现有外部 M3 作为参考线；
不训练 100% 臂，不把 M3 当作受控 100% 对照。E4 结论仍需标注“探索性”。

已完成 E4-0 与 GPU smoke：

- 新建 `data/sft_e4/`，按当前共享 P6 prompt 导出 `crohme_train25`（1,988）与
  `crohme_val`（884），不覆盖原 `data/sft/`（原 SFT 是旧 P4 prompt，不能直接用于 E4）。
- 审计 PASS：train25 是 train 的逐字段嵌套子集；train25/val 分组不重叠；与三个
  官方 test 无 ID 重叠；2,872 张图 SHA256 全部匹配；P6 prompt 共享。证据
  `data/sft_e4/audit.json`（SHA `cb4616fe…`）。
- 新增脚本：
  - `scripts/build_e4_sft.py`（P6 SFT 导出 + 审计）
  - `scripts/train_vlm_lora_e4.py`（smoke/formal 双模式；formal 需 `E4_FORMAL_CONFIRM=YES`）
  - `scripts/check_e4_preflight.py`（数据/环境/GPU 0 预检）
  - `scripts/check_e4_smoke.py`（smoke 产物检查）
  - `scripts/run_e4_smoke.sh`（`CONFIRM=E4_SMOKE`；GPU 忙时拒绝启动）
  - `scripts/wait_e4_smoke.sh`（等待 GPU 0 满足 `util<=20%` 且 `free>=24000 MiB`）
- CPU collator 检查 PASS：2 条样本、`input_ids/labels=(2,315)`、assistant-only
  label 73 tokens；见 `reports/phase5/e4_collator_check.json`。
- Preflight PASS；GPU 0 长时间被其他用户 vLLM 占用，后台 waiter 在 20:25 捕获
  短暂空闲窗口并完成 smoke（util≤20%、free≥24 GB 才启动）。日志
  `reports/phase5/e4_wait.log`、`reports/phase5/e4_smoke.log`。
- **smoke PASS**：32 样本 × 10 step，可训参数 33.03M/504 张量，loss 有限
  （均值 0.185，末步 0.286），训练 8.7 s，峰值 reserved 11,888 MiB；adapter
  保存到 `checkpoints/qwen3vl_lora/e4-25-smoke/`。单样本生成
  `(x^{3}-x^{2}-x)(2x-7)` 与 gold 完全一致；`check_e4_smoke.py` PASS。
- 第一次 smoke 曾因 `e4_meta.json` 的相对路径序列化 bug 失败，训练本身已完成；
  已修复为 `output.resolve()` + `is_relative_to`，重跑后通过。
- 未启动正式训练；未修改现有 M3 adapter、E1/E2/E5 结果或 E3 复核数据。

E4 仍不是完成状态；smoke 只是训练链路验证，正式 25% 训练仍需用户再次确认。

2026-12-16：为便于组内同伴独立完成 25% 正式训练，新增 [E4 25% 训练交付指导](../e4/E4_25_training_guide.md) 与冻结输入包 [E4_25_input_bundle.zip](../../reports/e4/E4_25_input_bundle.zip)（1,988 train25 + 884 val + canonical PNG + P6 prompt + 校验清单 + 选模辅助脚本）；尚未启动本机正式训练，等待同伴交付 adapter 后由本仓库统一评测。

## 18. 2026-12-14 E2-B：210 条 test-only 实拍导入

用户将 7 个新增压缩包放入
`data/photo_test/testonly_210/testonly_210_photo_zips/`，照片按公式编号命名
（1–210，PNG/JPG 混合）。本阶段只导入这批补充测试数据，不修改原 490 条
`photo_test` 的 manifest、fingerprint 或图片。

导入采用**独立 data root**，逻辑 split 仍为 `photo_test`，因此复用现有
runner/scorer/dashboard 契约，同时不触碰原 490 条冻结产物：

```text
data/photo_test/testonly_210/data_root/
  manifests/photo_test.jsonl             210 行
  photo_test/fingerprint.json
  processed/images/photo_test/           210 个 canonical PNG
```

导入命令：

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_210.py
```

审计 PASS（[photo_test_210_import.json](../../reports/phase5/photo_test_210_import.json)）：

- 210/210 编号各一张，无缺失/多余；7 位成员各 30 张；
- 210 张图均可解码并保存为 canonical PNG；EXIF 方向已校正，透明通道铺白底；
- 210 张图内容无重复，且与原 490 条无图片内容重复；
- 210 个公式唯一；与原 490 条、adapter train/val/dev、本仓库 train/val 的
  标签重叠均为 **0**；
- manifest SHA-256 `ea48768c0edd10e0294bd5f7c7e3f913e739b7ae098004fe8550506bcacd05c4`；
  isolated fingerprint SHA-256 `8baea0404bd0b69e7bbd29d8e1bbfa23d8d526989b3d624348fec355ef9fceda`；
- 原 490 条 manifest SHA-256 仍为 `84861f98…f5f1d8`，未改动。

人工视觉抽检：6 张 7×5 contact sheet 覆盖全部 210 张；未发现空白/不可读图片。
发现 1 条疑似“照片写法与冻结 gold 不一致”：
`photo_test_210_0112` gold 为 `\lim_{\gamma\to\infty}w=0`，照片下标更像 `r`；
按测试冻结原则**不修改**图片、标签或样本，也不据此后处理/调参。记录见
[photo_test_210_visual_qa.json](../../reports/phase5/photo_test_210_visual_qa.json)。

新增脚本：

```text
scripts/import_photo_test_210.py       导入 + 独立 fingerprint + 审计
scripts/run_phase5_e2b.sh             CONFIRM=E2B；仅 GPU 0；已有 scored 跳过
scripts/wait_phase5_e2b.sh            GPU 0 空闲窗口等待器（util<=20%、free>=24GB）
scripts/analyze_e2b_photo_test.py     汇总/分组/bootstrap/错误表
scripts/check_e2b_photo_test.py       210×3 完整性与冻结输入检查
```

模型评测命令（GPU 0 空闲窗口；只跑 M1/M2/M3，不跑 seed7）：

```bash
CONFIRM=E2B scripts/run_phase5_e2b.sh
# 或等待空闲窗口：
MAX_WAIT_MIN=720 scripts/wait_phase5_e2b.sh
```

2026-12-14 11:31 用户明确授权：**允许共用 GPU 0 串行运行 E2-B，每次只跑一个
模型，不终止或修改其他用户的 vLLM 进程**。GPU 0 的 vLLM 已连续运行约 3 天
（100% util、约 24–33 GB free）；E2-B 按 M1 → M2 → M3 串行执行，实际命令为
`CONFIRM=E2B GPU_ID=0 MIN_FREE_MIB=24000 MAX_UTIL=100 scripts/run_phase5_e2b.sh`。
没有终止、暂停或修改其他用户的进程。

评测结果（`latex-v2-strict` Norm-EM）：

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | **17.62%** | 0.00% | 47.13% | 42.95% | 84.76% | 15.24% | 2,626.5 | 4,602.1 |
| M2 Qwen 零样本 | **60.00%** | 9.52% | 8.37% | 8.47% | 100.00% | 0.00% | 982.4 | 1,767.7 |
| M3 Qwen LoRA | **73.33%** | 73.33% | 5.24% | 5.94% | 100.00% | 0.00% | 1,351.4 | 2,339.8 |

writer-cluster 配对 bootstrap：M2−M1 +42.38 pp [34.29,51.43]；M3−M1
+55.71 pp [48.10,63.81]；M3−M2 +13.33 pp [10.00,16.19]。E2-B 与 E2 490 的
差异为 M1 +0.89 pp、M2 −2.45 pp、M3 **−10.34 pp**：M3 在训练公式不相交的
210 条上仍明显优于 M2，但 E2 的 83.67% 确实包含公式熟悉度带来的乐观偏差。
完整分析见 [E2-B 报告](../../docs/report/e2b_photo_test_210_results.md)。

评测与分析命令：

```bash
CONFIRM=E2B GPU_ID=0 MIN_FREE_MIB=24000 MAX_UTIL=100 scripts/run_phase5_e2b.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2b_photo_test.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e2b_photo_test.py
```

产物：

```text
results/runs/phase5-e2b-{bttr,qwen3vl_zero,qwen3vl_lora}-photo_test_210/
results/summary/e2b_photo_test_210_results.json / .csv
reports/phase5/e2b_error_cases.csv
reports/phase5/e2b_completeness.json
reports/phase5/e2b_analysis.log
reports/phase5/e2b_completeness.log
docs/report/e2b_photo_test_210_results.md
```

`check_e2b_photo_test.py` PASS：3 个 run ×210 条预测/样本指标，data_root 和
manifest SHA 与冻结输入一致；E2-B 未用于训练、选模或调参。


## 19. 2026-12-17/18 E4-25 交付核查、统一评测与分析

2026-12-17 同伴交付 `E4_25_delivery.zip`（zip SHA256 `ebd7b15e20cac6fb0b043cf99e221fa02cea67e96c0963d771bd43fae167976d`；交付包共 31 文件，checksums 清单 30 项校验全部通过；输入 train25/val884/P6 与交付 manifest SHA 一致；4 个 adapter 均 504 张量/33,030,144 参数，selected 与 epoch3 字节一致；训练 3 epoch/189 步/1,207 s，loss 有限无中断；正式训练峰值显存未记录）。

整合位置：

- `checkpoints/qwen3vl_lora/e4-25/{epoch1,epoch2,epoch3,selected}/`，provenance 同目录 `PROVENANCE.md`
- `reports/e4/E4_25_delivery/`（README、metadata、logs、val_predictions、参考脚本；`integration_checks.json` 由 `scripts/verify_e4_delivery.py` 生成）
- `configs/vlm_lora_e4_25.yaml`、`scripts/run_phase5_e4.sh`、`scripts/evaluate_e4_symlg.py`、`scripts/analyze_e4_25.py`

实际运行（当日 GPU 0 被其他用户任务占用；用户明确授权临时共享 GPU 1 串行执行，未终止/修改他人进程）：

```bash
PYTHONPATH=src envs/cv-vlm/.venv/bin/python -I scripts/verify_e4_delivery.py
CONFIRM=E4 GPU_ID=1 ALLOW_SHARED_GPU=1 EPOCHS="1 2 3" \
  DATASETS="val test2014 test2016 test2019 photo_test photo_test_210" \
  scripts/run_phase5_e4.sh
PYTHONPATH=src .cache/phase1/official/.venv/bin/python scripts/evaluate_e4_symlg.py --epoch 3
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e4_25.py --write-report
```

结果摘要（层 A `latex-v2-strict`，统一 runner/scorer）：

- val884 三 epoch 统一复核：73.19%/74.66%/75.11%（仍按固定规则选中 epoch3）；交付 helper（batch8）为 73.87%/74.43%/75.79%，差异来自 batch1/batch8 少量生成差异。
- 选中 epoch3：E1 60.08%（test2014/2016/2019=64.30%/58.06%/58.55%）、E2 78.37%、E2-B 71.43%；层 B 61.28%/78.98%/73.33%；SymLG 61.66%/78.37%/73.33%。
- 相对 M2：层 A +7.77/+15.92/+11.43 pp；相对 M3 参考线：−2.07/−5.31/−1.90 pp（E2-B CI 含 0）。
- epoch 敏感性：E1 为 61.82%/60.86%/60.08%，E2 为 78.37%/78.16%/78.37%，E2-B 为 75.24%/73.33%/71.43%（epoch1 在 E1/E2-B 更高；不得按测试集改选 checkpoint，报告保留 epoch3 并讨论选模偏差）。
- 训练标签重叠：val884 425/884（48.08%）标签在 train25；E1 15/3,332（0.45%）；E2 173/490（35.31%）；E2-B 0/210。
- 统一评测推理峰值：allocated 8.48–8.51 GiB / reserved 8.59–8.61 GiB；E1 p50 1.14–1.20 s、E2/E2-B 1.22/1.37 s（共享 GPU 1，仅作记录，不用于主表效率排名）。
- 报告、`docs/e4/E4_25_integration_report.md` 与 `results/summary/e4_25_results.json`、`e4_25_symlg.json` 已同步；未启动新训练、未修改 M3/主实验协议/Web、未提交或推送。
