# Phase 7｜技术报告、PPT/讲稿与最终验收

日期 2026-12-12 至 2026-12-14。范围：按课程 PDF 三项交付和 Phase 7 提示词，先完成技术报告 Markdown 初稿；PPT、逐页讲稿、QA、Word/PDF 版和最终验收尚未生成。

## 状态总览

| 项目 | 状态 | 产物/证据 |
| --- | --- | --- |
| 交付物要求核查 | PASS | 课程 PDF 第 1–6 页；Phase 7 prompt；SRS |
| 技术报告 Markdown | PASS（初稿） | [docs/report/report.md](../report/report.md) |
| 摘要/关键词/背景/意义 | PASS | report.md §摘要、§1 |
| 现有产品调研 | PASS（文档核查） | report.md §2；Mathpix/MyScript/OneNote/HTN |
| 相关工作 | PASS | report.md §3；BTTR/CROHME/Qwen3-VL/Uni-MuMER |
| 数据与实拍 | PASS（含边界） | report.md §4；CROHME、490 实拍、210 test-only |
| BTTR 方法/复现 | PASS | report.md §5.1、§7.1 |
| 零样本/LoRA | PASS（外部 adapter 说明） | report.md §5.2–5.3；§7 |
| 实验协议/指标 | PASS | report.md §6；Norm-EM/官方结构区别 |
| 官方 SymLG 结构 ExpRate | PASS（E1；gold-LaTeX 口径） | `docs/report/structural_exp_rate.md`；`results/summary/structural_exp_rate.json` |
| 主结果 | PASS | report.md §7；E1/E2/E2-AUX/E2-B |
| 消融/鲁棒性 | PASS（含边界） | report.md §8.1；E5 200×7 完成；E4 25% smoke 通过、正式未跑；E2-B 210 张完成（M1 17.62%/M2 60.00%/M3 73.33%） |
| 失败分析 | PASS（自动+reviewer1 单人 104/104；双人待补） | report.md §9；`e3_failure_review.md`；E3 104 条人工复核 |
| 应用架构/界面/功能 | PASS | report.md §10；Web 截图与联调 |
| 局限与展望 | PASS | report.md §11 |
| 参考文献 | PASS | report.md §参考文献 |
| 复现附录 | PASS | report.md 附录 A |
| Word/PDF 版 | NOT_RUN | 待排版 |
| PPT（10 分钟） | NOT_RUN | 待制作 |
| 逐页讲稿 | NOT_RUN | 待制作 |
| QA（≥8 问） | NOT_RUN | 待制作 |
| 最终验收清单 | NOT_RUN | 待制作；report.md 附录 B 为初版 |

## 已核对的真实口径

- E1 官方 test：M1 28.57%、M2 52.31%、M3 62.15%（3,332 条/模型，层 A Norm-EM）。
- E2 490 实拍：M1 16.73%、M2 62.45%、M3 83.67%；seed7 附录 6.33%。
- E2 公式与 adapter train 重叠 459/490；不能当作未见公式泛化。
- E2-B 210 条 test-only 照片已于 2026-12-14 导入（独立 data root、审计 PASS）并完成三模型评测：M1 17.62%、M2 60.00%、M3 73.33%；M3 比 E2 490 低 10.34 pp，但仍比 M2 高 13.33 pp（writer-cluster CI [10.00,16.19]）。详见 `docs/report/e2b_photo_test_210_results.md`。
- E1 官方 SymLG 结构 ExpRate 已完成（冻结预测、gold-LaTeX 口径）：M1/M2/M3 合并 29.09%/60.52%/63.79%，仅结构 46.97%/82.21%/83.83%；所有 Norm-EM 正确样本也都 SymLG 正确。详见 `docs/report/structural_exp_rate.md`；E2/E2-B/E5 仍只报告 Norm-EM；E4 仅探索性 25% smoke 通过、正式未跑；E5 已完成（200 条 test2019 × 7 条件）。
- E5：M1 clean 25.5%，blur-heavy 3.5%、illumination-heavy 6.5%；M2 53.0–57.0%，M3 64.0–68.0%；M2/M3 所有条件 CI 含 0。
- E3：E1 长公式（≥20）M1/M2/M3 9.12%/38.39%/52.21%；E2 M3 writer 75.7–95.7%；reviewer1 已完成 104/104；自动/人工完全一致 55/70，5 条 M2 被判为仅花括号/布局差异；第二 reviewer 待补。
- M3 是同伴外部 adapter，非本仓库训练；val884 被污染。

## 未完成/待办

1. E3 双人复核：在 104 条已单人复核样本上补第二 reviewer/仲裁；
2. 官方结构 ExpRate（SymLG）E1 已完成，见 `docs/report/structural_exp_rate.md`；E2/E2-B/E5 仍为 Norm-EM；
3. 技术报告 Word/PDF 排版；
4. 10 分钟 PPT（约 12–14 页）、逐页讲稿（约 10 分钟）、至少 8 个 QA；
5. 最终验收清单、演示备份、README/结果索引最后核对。

## 边界

- 本阶段只写报告/整理证据，没有重新训练、没有在 photo_test 上调参；
- 未生成的文件一律标 `NOT_RUN`，不冒充已交付；
- 报告中所有实际数字可追溯到 `results/runs`、`results/summary` 和 `reports/phase*`。
