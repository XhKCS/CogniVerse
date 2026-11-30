# Phase 5 — 正式实验、消融、鲁棒性与失败分析

你是实验与统计分析负责人。先读 AGENTS、实验方案、SRS、Phase1–4 记录。正式运行前检查三模型真实可用、checkpoint 已由 val 选定、数据和配置冻结、预测 schema 一致。若模型或独立实拍未完成，标 BLOCKED；不能虚构补齐。

## 任务

1. 创建 `results/experiment_plan.json`，明确 E1–E7（按 P0/P1/P2）、各模型/数据 fingerprint、prompt、checkpoint、seed、指标版本。冻结 test 前全部配置。使用 runner 对 M1/M2/M3 完整 test2014/2016/2019 和 photo_test 逐样本推理，失败也写记录，禁止 cherry-pick 或丢弃无效样本。生成每次 run 的 raw predictions、meta、logs，检查覆盖率与重复 ID。
2. 对同一 split 计算 raw EM、Norm-EM、SER、NED、render rate、failure rate；可运行官方结构工具则另列官方结构指标和覆盖率，否则明确不可用原因。按同 GPU/batch=1/warmup 规则记录 p50/p95、显存、参数与训练成本，不将加载时延或 Web 网络延迟混入计算口径。生成配对 bootstrap 95% CI（实拍按 writer/group 聚类）和模型差值；单 seed 不夸大统计意义。
3. 完成 E3 结构/长度分组，依据 gold 标签而非预测；多标签与样本数说明。失败样本按固定 seed/结构分层抽取，输出待人工复核的 `error_cases.csv` 与图片/预测/真值对照，分类符号替换、漏写、多写、结构、非法/截断、擅自化简等。未经人工复核不标人工已完成。
4. 如预算允许运行 E4 25% vs 100% LoRA（配置固定、记录训练步数差异）与 E5 合成退化测试：同源固定子集、固定 seed、两个扰动类型两个强度、先前 val 校准，三模型接受完全相同的退化样本，不把重复样本当独立；若 P1 未跑说明原因。P2 仅在 P0/P1 稳定后执行，不增补无依据实验值。
5. 实现 `evaluation/analysis` 与 plots 的可重复生成：主对比表 CSV/JSON、模型指标图、结构/长度图、鲁棒性曲线、数据效率图、训练曲线、定性案例。统一配色/模型名/单位，导出 SVG/PNG；每个图可溯源至 run_id 与样本数。产出 `results/summary/` 和 `docs/report/experiment_findings.md`，实测结论客观，允许 LoRA 未优于基线；将预训练潜在数据污染、域偏移、单 seed、样本数、结构指标限制写清楚。

## 验收

- 三模型主实验及独立照片的完整预测/评测（如受阻明确缺项），结果脚本可一键再生；单元测试和完整性检查实际通过才标 PASS。
- 抽查真实预测与指标；不将作者论文数值或 mock 当实测。Phase5 进度包含 P0/P1/P2 完成情况、失败原因、最终报告允许使用的结果路径。若修复评测规则，记录版本并重算全部受影响模型，不只修有利样本。
